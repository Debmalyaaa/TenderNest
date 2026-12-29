"""Creates the sample knowledge-base documents and the test RFPs for manual testing.

Run from the project root:  python scripts/make_sample_documents.py

It writes real, text-based PDF files (no AI is used, and the content is always the same):
  sample_data/knowledge_base/past_bids/     3 past bid responses (ICICI Bank, Axis Bank, Globex Retail)
  sample_data/knowledge_base/company_docs/  8 company documents (profile, security, DR, SLA, ...)
  sample_data/rfps/                         3 test RFPs (HSBC, Northwind Insurance, a quick 8-question one)

How this file is organised:
  1. A small PDF writer that turns a list of "blocks" into a file.
  2. The content, written as plain Python data. To change a document, edit its text below and run the script again.

A block is a tuple. The kinds used are:
  ("h1", "1. Heading")                          a numbered section heading
  ("p", "Some text")                            a paragraph
  ("bullets", ["one", "two"])                   a bullet list
  ("table", [["Head", "Head"], ["a", "b"]])     a table (the first row is the header row)
  ("qa", "1.1", question, answer, table_or_None)  a bid question with our "Response:" (answer lines starting with "- " become bullets)
  ("q", "1.1", question)                        an RFP question as one numbered paragraph
  ("qtable", [["1.1", "Question", ""], ...])    RFP questions inside a drawn table (No., Requirement, Vendor response)
  ("pagebreak",)                                start a new page
"""
import sys
from pathlib import Path

# Lets "from app..." work when this file is run directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymupdf  # noqa: E402

from app.config import PROJECT_ROOT  # noqa: E402

SAMPLE_DIR = PROJECT_ROOT / "sample_data"
PAST_BIDS_DIR = SAMPLE_DIR / "knowledge_base" / "past_bids"
COMPANY_DOCS_DIR = SAMPLE_DIR / "knowledge_base" / "company_docs"
RFP_DIR = SAMPLE_DIR / "rfps"

COMPANY = "ABC Technologies Private Limited"
BRAND_COLOUR = "1F3A5F"  # dark blue used for headings


# ----------------------------------------------------------------- PDF writer
# The PDF is laid out by hand (line by line) with the standard Helvetica font, so the text
# extracts cleanly (no "fi" ligature characters) and works like a normal text-based PDF.

PAGE_WIDTH, PAGE_HEIGHT = 595, 842  # A4 in points
MARGIN_X = 56
MARGIN_TOP = 72
MARGIN_BOTTOM = 66
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X
BODY_SIZE = 10.5
LINE_HEIGHT = 15.5
GREY = (0.35, 0.35, 0.35)
BRAND_RGB = tuple(int(BRAND_COLOUR[i:i + 2], 16) / 255 for i in (0, 2, 4))


class PdfPage:
    """Keeps track of the current page and the 'cursor' (y) while text is placed from top to bottom."""

    def __init__(self) -> None:
        self.pdf = pymupdf.open()
        self.page = None
        self.y = 0.0
        self.new_page()

    def new_page(self) -> None:
        self.page = self.pdf.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        self.y = MARGIN_TOP

    def make_room(self, height: float) -> None:
        if self.y + height > PAGE_HEIGHT - MARGIN_BOTTOM:
            self.new_page()

    def wrap(self, text: str, width: float, font: str = "helv", size: float = BODY_SIZE, first_line_indent: float = 0) -> list[str]:
        text.encode("cp1252")  # the standard font cannot draw other characters (such as the rupee sign), so fail early
        lines: list[str] = []
        current = ""
        for word in text.split():
            trial = (current + " " + word).strip()
            available = width - (first_line_indent if not lines else 0)
            if current != "" and pymupdf.get_text_length(trial, fontname=font, fontsize=size) > available:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
        return lines

    def paragraph(self, text: str, size: float = BODY_SIZE, bold: bool = False, color=(0, 0, 0), label: str = "",
                  indent: float = 0, space_before: float = 0, space_after: float = 7, keep_with_next: float = 0) -> None:
        """Draws wrapped text. An optional bold label (such as 'Response:') starts the first line."""
        font = "hebo" if bold else "helv"
        line_height = size * 1.48
        label_width = pymupdf.get_text_length(label + " ", fontname="hebo", fontsize=size) if label else 0
        lines = self.wrap(text, CONTENT_WIDTH - indent, font, size, first_line_indent=label_width)
        self.y += space_before
        self.make_room(line_height * min(len(lines), 2) + keep_with_next)  # never leave a lone heading at the bottom
        for index, line in enumerate(lines):
            self.make_room(line_height)
            x = MARGIN_X + indent
            baseline = self.y + size
            if index == 0 and label:
                self.page.insert_text((x, baseline), label, fontname="hebo", fontsize=size, color=color)
                x += label_width
            self.page.insert_text((x, baseline), line, fontname=font, fontsize=size, color=color)
            self.y += line_height
        self.y += space_after

    def bullets(self, items: list[str]) -> None:
        for item in items:
            lines = self.wrap(item, CONTENT_WIDTH - 22)
            self.make_room(LINE_HEIGHT * min(len(lines), 2))
            self.page.draw_circle((MARGIN_X + 11, self.y + 7), 1.6, color=(0, 0, 0), fill=(0, 0, 0))
            for line in lines:
                self.make_room(LINE_HEIGHT)
                self.page.insert_text((MARGIN_X + 22, self.y + BODY_SIZE), line, fontname="helv", fontsize=BODY_SIZE)
                self.y += LINE_HEIGHT
            self.y += 2
        self.y += 6

    def table(self, rows: list[list[str]], fixed_widths: tuple = ()) -> None:
        # Column widths follow the longest text in each column (with a minimum), so short columns stay narrow.
        weights = list(fixed_widths) or [min(max(len(row[column]) for row in rows), 60) + 8 for column in range(len(rows[0]))]
        widths = [CONTENT_WIDTH * weight / sum(weights) for weight in weights]
        all_wrapped = [[self.wrap(text, width - 10, "hebo" if row_index == 0 else "helv", 9.5) for text, width in zip(row, widths)]
                       for row_index, row in enumerate(rows)]
        row_heights = [max(len(lines) for lines in wrapped) * 13.5 + 8 for wrapped in all_wrapped]
        if sum(row_heights) < 500:  # a table that fits on one page is kept together
            self.make_room(sum(row_heights))
        for row_index, (wrapped, height) in enumerate(zip(all_wrapped, row_heights)):
            font = "hebo" if row_index == 0 else "helv"
            self.make_room(height)
            x = MARGIN_X
            for lines, width in zip(wrapped, widths):
                cell = pymupdf.Rect(x, self.y, x + width, self.y + height)
                self.page.draw_rect(cell, color=(0.6, 0.6, 0.6), fill=(0.87, 0.9, 0.94) if row_index == 0 else None, width=0.6)
                for line_index, line in enumerate(lines):
                    self.page.insert_text((x + 5, self.y + 14 + line_index * 13.5), line, fontname=font, fontsize=9.5)
                x += width
            self.y += height
        self.y += 10


def write_pdf(file_path: Path, header_text: str, title: str, subtitle: str, meta_lines: list[str], blocks: list[tuple]) -> None:
    layout = PdfPage()
    # Title block
    layout.paragraph(title, size=22, bold=True, color=BRAND_RGB, space_before=24, space_after=6)
    if subtitle:
        layout.paragraph(subtitle, size=12, color=GREY, space_after=12)
    for line in meta_lines:
        layout.paragraph(line, space_after=2)
    layout.y += 8

    for block in blocks:
        kind = block[0]
        if kind == "h1":
            layout.paragraph(block[1], size=14, bold=True, color=BRAND_RGB, space_before=10, space_after=5, keep_with_next=40)
        elif kind == "h2":
            layout.paragraph(block[1], size=12, bold=True, color=BRAND_RGB, space_before=6, space_after=4, keep_with_next=30)
        elif kind == "p":
            layout.paragraph(block[1])
        elif kind == "bullets":
            layout.bullets(block[1])
        elif kind == "table":
            layout.table(block[1])
        elif kind == "qa":
            _, number, question, answer, table = block
            layout.paragraph(f"{number}  {question}", bold=True, space_before=5, space_after=3, keep_with_next=45)
            first_line = True
            plain_lines = []
            for line in answer.split("\n"):
                if line.startswith("- "):
                    plain_lines.append(line[2:])
                    continue
                if plain_lines:
                    layout.bullets(plain_lines)
                    plain_lines = []
                layout.paragraph(line, label="Response:" if first_line else "")
                first_line = False
            if plain_lines:
                layout.bullets(plain_lines)
            if table:
                layout.table(table)
        elif kind == "q":
            layout.paragraph(f"{block[1]} {block[2]}")
        elif kind == "qtable":
            layout.table([["No.", "Requirement", "Vendor response"]] + block[1], fixed_widths=(0.09, 0.61, 0.30))
        elif kind == "pagebreak":
            layout.new_page()

    # Header and "Page X of Y" footer on every page
    pdf = layout.pdf
    for number, page in enumerate(pdf, start=1):
        page.insert_text((MARGIN_X, 38), header_text, fontname="helv", fontsize=8.5, color=GREY)
        page.draw_line((MARGIN_X, 46), (PAGE_WIDTH - MARGIN_X, 46), color=(0.7, 0.7, 0.7), width=0.5)
        page.insert_text((MARGIN_X, PAGE_HEIGHT - 36), "Confidential", fontname="helv", fontsize=8.5, color=GREY)
        footer = f"Page {number} of {len(pdf)}"
        footer_width = pymupdf.get_text_length(footer, fontname="helv", fontsize=8.5)
        page.insert_text((PAGE_WIDTH - MARGIN_X - footer_width, PAGE_HEIGHT - 36), footer, fontname="helv", fontsize=8.5, color=GREY)
    pdf.set_metadata({"title": title, "author": COMPANY, "creationDate": "", "modDate": "", "producer": "", "creator": ""})
    pdf.save(str(file_path))
    pdf.close()


def write_document(file_path: Path, header_text: str, title: str, subtitle: str, meta_lines: list[str], blocks: list[tuple]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(file_path, header_text, title, subtitle, meta_lines, blocks)


# ============================================================================
# CONTENT 1: PAST BID RESPONSES
# Each bid is plain data: sections -> (question, answer, optional table).
# Questions are numbered automatically (1.1, 1.2, 2.1, ...).
# ============================================================================

ICICI_BID = {
    "file": PAST_BIDS_DIR / "icici_bank_bid_response_2025_03.pdf",
    "header": "ABC Technologies  |  Response to ICICI Bank RFP  |  March 2025",
    "title": "Response to Request for Proposal: Application Managed Services for Retail Banking",
    "subtitle": "Submitted to ICICI Bank by ABC Technologies Private Limited",
    "meta": [
        "Client: ICICI Bank (banking)",
        "Submitted by: ABC Technologies Private Limited, Pune, India",
        "Date of submission: 10 March 2025",
        "Approved by: Priya Sharma (Bid Manager)",
    ],
    "intro": (
        "Thank you for inviting ABC Technologies to respond to your request for proposal for application managed services "
        "for your retail banking platforms. This document contains our answers to the questions in your RFP, section by section. "
        "Each answer was prepared by the people who would deliver the service and approved by our Bid Manager before submission. "
        "Commercial and legal answers are specific to this proposal."
    ),
    "sections": [
        ("Company Overview and Experience", [
            ("Provide a brief overview of your company, its size and its experience in banking IT services.",
             "ABC Technologies is an IT services company founded in 2008 and headquartered in Pune, with about 4,200 employees across Pune, Bengaluru, Chennai and Mumbai. "
             "We provide application development, managed services and cloud migration for banks and financial institutions, and our banking practice has more than 15 years of history. "
             "Around 1,400 of our people work on banking and financial services accounts. We are certified to ISO 27001 and SOC 2 Type II, and we run our delivery from three centres in Pune, Bengaluru and Chennai.", None),
            ("Describe your experience with large banks in India and the scale of the programmes you have supported.",
             "We have supported ICICI Bank programs since 2019, including a card operations platform and a digital onboarding application. More broadly, our banking practice serves more than 20 banks and financial institutions in India. "
             "Typical engagements involve 40 to 150 people, run for three to five years, and cover application support, enhancements and releases for systems that handle millions of transactions a day. "
             "Most of our banking contracts have been renewed at least once, which we see as the clearest sign of client satisfaction.", None),
            ("Can you provide customer references for similar projects?",
             "Yes. We can provide references from three banking clients for core system modernisation, digital channels and managed services. "
             "Reference calls are arranged by our Bid Manager after the shortlisting stage and with the client's consent. "
             "For each reference we will share the scope, the team size, the contract duration and a named contact who can speak about our delivery. "
             "We are also happy to arrange a visit to one of our delivery centres.", None),
            ("How do you use artificial intelligence and innovation in the delivery of managed services?",
             "Our innovation lab in Pune works with delivery teams to apply AI where it saves effort without adding risk. Current uses are:\n"
             "- AI-assisted generation of test cases and regression packs.\n"
             "- Anomaly detection on application logs, so problems are found before customers see them.\n"
             "- Automatic suggestion of ticket category and priority at the L1 desk.\n"
             "Every AI output is reviewed by an engineer before it is used. Client data is never used to train public models, and any use of generative AI on client data needs the client's written approval and runs in an isolated environment.", None),
            ("Describe your environmental, social and governance (ESG) policies.",
             "ABC Technologies has a board-approved sustainability policy and publishes an annual sustainability report. Our offices use energy-efficient lighting and cooling, we recycle electronic waste through certified vendors, and we have reduced printing through paperless workflows. "
             "On the social side, our corporate social responsibility programme funds digital skills training for students from underprivileged backgrounds, and we run an annual diversity hiring plan. Governance is covered by our code of conduct, an anti-bribery policy and a whistle-blower channel that is open to all employees.", None),
        ]),
        ("Delivery Methodology and Governance", [
            ("Describe the delivery methodology you will follow for this engagement.",
             "We follow an agile delivery model with two-week sprints. The release plan is agreed at the start, each sprint ends with a demonstration to the Bank's business team, and a retrospective feeds improvements into the next sprint. "
             "Operations work follows ITIL practices for incident, change and problem management. Every change passes code review, automated tests and a release approval before it reaches production. "
             "A weekly status report and a monthly steering committee keep the Bank informed of progress, risks and decisions needed.", None),
            ("How will you report progress and what governance meetings do you propose?",
             "We propose a three-level governance structure. Day to day, the Delivery Manager meets the Bank's service owner every week to review the status report, open risks and upcoming releases. "
             "A monthly steering committee reviews SLA performance, financials and the improvement plan. Once a quarter, senior leaders from both sides review the relationship. "
             "At the committee we share the SLA dashboard, incident trends and the register of actions. For ICICI Bank accounts that we already support, the steering committee also reviews joint roadmap items.", None),
        ]),
        ("Team, Transition and Knowledge Transfer", [
            ("Describe the proposed team structure, roles and staffing model.",
             "Each engagement has a Delivery Manager, a Technical Architect, team leads for each workstream, and developers and testers sized to the scope. "
             "The Delivery Manager is the single point of accountability and stays on the account for the full contract. "
             "For a managed services engagement of this size we propose:\n"
             "- A Delivery Manager and a Technical Architect.\n"
             "- Three workstream leads for channels, payments and reporting.\n"
             "- An L1 and L2 support team, with 24x7 cover for critical issues.\n"
             "- A quality assurance lead and a release manager.\n"
             "We keep a bench of trained engineers so that any leaver can be replaced quickly.", None),
            ("How do you manage attrition and how quickly are leavers replaced?",
             "Annual attrition on our managed services accounts has been about 11%, well below the industry average. We keep a trained bench, and replacements for a departing engineer start within 10 working days. "
             "Every team member must complete handover notes before leaving, and we overlap the outgoing and incoming engineer for at least two weeks for critical roles. "
             "Key roles such as the Delivery Manager and the Technical Architect are named in the contract and cannot be changed without the Bank's consent.", None),
            ("Describe your transition and onboarding plan for taking over the services.",
             "Transition takes about 8 weeks in four stages: discovery, knowledge transfer, shadow support and reverse shadow, where the outgoing team observes us. "
             "We prepare a runbook for each application and hold a formal go-live readiness review before we take over. "
             "For ICICI Bank we completed a similar transition for a card operations platform in 8 weeks, with no service interruption and no P1 incident during the cut-over. "
             "A transition manager owns the plan, and progress is reported to the steering committee every week.", None),
            ("How will you capture knowledge from the existing team and keep it current?",
             "Knowledge is captured in three ways: documented walk-throughs recorded by the outgoing team, a runbook for every application, and hands-on shadowing where our engineers handle live tickets with the outgoing team watching. "
             "All material is stored in a shared knowledge base, and each article has a named owner. "
             "During the contract, engineers must update the runbook whenever they resolve a new type of incident, and the Delivery Manager reviews the knowledge base every quarter.", None),
        ]),
        ("Support and Service Levels", [
            ("What are your support hours and escalation matrix?",
             "Priority 1 and Priority 2 incidents are supported 24x7x365. Priority 3 and Priority 4 requests are handled from 9:00 to 18:00 IST on working days. "
             "Escalation moves from the L1 support desk to L2 engineers, then to the Delivery Manager, and finally to the Head of Delivery, with defined time limits at each step. "
             "The escalation matrix, including names and phone numbers, is agreed during transition and reviewed every quarter.", None),
            ("Explain how incidents are prioritised and what response and resolution times apply.",
             "Incidents are prioritised by business impact and urgency, agreed with the Bank during transition. Priority 1 means a critical service is down or customers cannot transact. "
             "The table below shows our response and resolution targets. Times are measured from the moment the ticket is logged, and the clock stops only when the Bank's own action is needed. If a ticket is raised at the wrong priority, the service desk and the Bank's service owner can agree a change.",
             [["Priority", "Example", "Response", "Resolution"],
              ["P1 (critical)", "Service down", "15 minutes", "4 hours"],
              ["P2 (high)", "Major function degraded", "30 minutes", "8 hours"],
              ["P3 (medium)", "Minor function affected", "2 working hours", "3 working days"],
              ["P4 (low)", "Request or query", "1 working day", "10 working days"]]),
            ("What service levels (SLAs) do you offer for availability and incident response?",
             "We commit to 99.9% monthly availability for managed services. For Priority 1 incidents we respond within 15 minutes and resolve within 4 hours; for Priority 2 we respond within 30 minutes and resolve within 8 hours. "
             "Service credits apply when these targets are missed, as defined in the SLA schedule: 2% of the monthly service fee if availability falls between 99.5% and 99.9%, 5% between 99.0% and 99.5%, and 10% below 99.0%. "
             "Availability is measured every month, and planned maintenance agreed with the Bank is not counted.", None),
            ("Describe your problem management process for incidents that keep returning.",
             "Any incident that occurs three times in 30 days, and every Priority 1 incident, is moved into problem management. A problem owner is named, the root cause is found with a structured analysis, "
             "and a permanent fix is planned and tracked until it is released. The root cause report is shared with the Bank within 5 working days. "
             "We review recurring problems at the monthly steering committee and report the percentage of problems closed within the agreed time as an SLA indicator.", None),
        ]),
        ("Security, Privacy and Compliance", [
            ("How do you encrypt customer data at rest and in transit?",
             "Data at rest is encrypted with AES-256 and data in transit is protected with TLS 1.2 or higher. Encryption keys are stored in a hardware-backed key management service and rotated every 12 months. "
             "Access to keys is limited to a small named group and every use is logged. Backups are encrypted with the same standards, and removable media are blocked on all workstations used for the Bank's work.", None),
            ("Explain your access control and identity management practices.",
             "Access is granted on a least-privilege basis through role-based access control and reviewed every quarter. Multi-factor authentication is mandatory for all remote and privileged access. "
             "Privileged sessions are recorded, and access is removed within 24 hours when a person leaves the project. "
             "Shared accounts are not allowed, and every request for access needs approval from the Bank's service owner and our Delivery Manager.", None),
            ("List the security and quality certifications your organisation holds.",
             "ABC Technologies holds ISO 27001 and SOC 2 Type II certifications. Both are audited every year by independent external auditors. "
             "The current certificates and audit summaries can be shared under NDA. We also follow the RBI guidelines on outsourcing of IT services and support the Bank's own audits of our delivery centres. Surveillance audits take place every year, and we share any major finding together with the action taken.", None),
            ("Where will our data be stored and processed? Confirm data residency.",
             "All customer data is stored and processed in data centres located in India, in Mumbai and Pune. Data is not transferred outside India without the client's written approval. "
             "This setup supports the RBI data localisation requirements for payment and banking data. "
             "Engineers outside India do not receive access to production data, and any sub-processor that handles data is named in the contract and approved by the Bank.", None),
            ("Describe your security incident response process and when the Bank would be told.",
             "Our security operations team monitors systems 24x7 and follows a documented incident response plan with detection, containment, investigation and recovery steps. "
             "We alert the client within 4 hours of confirming an incident that affects their data, and we send a formal written notification within 24 hours. "
             "A written root cause report follows within 5 working days. Vulnerability scans run every month, and independent penetration tests are carried out twice a year.", None),
        ]),
        ("Backup and Disaster Recovery", [
            ("How frequently is data backed up, and how long are backups retained?",
             "We take daily incremental backups and a full backup every week. Daily backups are kept for 35 days and monthly full backups for 12 months. "
             "Backup jobs are monitored and failures are fixed the same day. A restore test is performed every quarter, and the results are shared with the Bank. "
             "Backup copies are encrypted and stored in a different location from the production systems.", None),
            ("State your disaster recovery plan, including the recovery time objective (RTO) and recovery point objective (RPO).",
             "Our disaster recovery design provides an RTO of 4 hours and an RPO of 15 minutes. Data is replicated continuously to a secondary site, and failover is tested twice a year. "
             "A written DR plan lists the people, the order in which systems are restored and the decision points. "
             "After every test we share a report with findings and fix any gaps within the agreed time.", None),
        ]),
        ("Commercials and Legal", [
            ("Provide your commercial proposal with the total contract value.",
             "The proposal for ICICI Bank is a fixed price of INR 4.8 crore for the first year of managed services, covering the team described in this response, 24x7 cover for critical issues and the governance model. "
             "The price excludes GST, which is charged at the prevailing rate, and is valid for 90 days from the date of submission. "
             "Renewal years are priced with an annual increase of 5%. Change requests outside the agreed scope are charged separately using the rate card below.", None),
            ("Provide a rate card for architects, senior engineers and engineers (hourly rates) for change requests.",
             "The time and material rate card for change requests is given below. Rates are for engineers working from our delivery centres in India and exclude GST. "
             "They are fixed for the first year and are revised by no more than 5% a year after that. The rates apply only to work approved in writing by the Bank through the change control process.",
             [["Role", "Rate per hour (INR)"],
              ["Architect", "2,400"],
              ["Senior engineer", "1,500"],
              ["Engineer", "950"]]),
            ("What payment terms do you propose?",
             "We propose that fixed fees are invoiced monthly in arrears, in twelve equal instalments, and that change requests are invoiced when the work is accepted. "
             "Payment is due 30 days from receipt of a correct invoice. If the Bank disputes part of an invoice, it pays the undisputed amount and we resolve the rest through the governance meetings. "
             "Any service credits owed under the SLA are set off against the next invoice.", None),
            ("Please state your limitation of liability and indemnity terms.",
             "As agreed with ICICI Bank, our total liability is capped at 100% of the annual contract value, except for data breach and intellectual property claims, which are capped at 200%. "
             "We provide indemnity for third-party intellectual property claims. Indirect and consequential losses are excluded. "
             "These terms apply to this contract only and are subject to final contract negotiation. Any change to these caps would need to be agreed by both parties in the final contract.", None),
        ]),
        ("Tools and Integration", [
            ("Which tools do you use for tracking tasks and incidents?",
             "We use Jira for planning and tracking work, Confluence for documentation, and ServiceNow for incident, change and problem tickets. Code is held in Git with automated builds and tests in Jenkins, and SonarQube checks code quality on every build. "
             "Splunk and Grafana give us monitoring dashboards and alerts. The Bank receives read access to the dashboards and tickets so it can follow the work in real time. "
             "If the Bank prefers its own ITSM tool, we can work in it and integrate with our monitoring.", None),
            ("Explain how your solution integrates with our core banking system.",
             "Our solution is integrated with ICICI's Finacle core banking platform through the bank's API gateway and message queues. "
             "The integration was built, tested and certified together with the ICICI architecture team. It supports real-time account inquiry and batch file exchange. "
             "Messages are validated at the gateway, failed messages are retried and then parked in a queue for review, and the interface is monitored around the clock.", None),
        ]),
    ],
}

AXIS_BID = {
    "file": PAST_BIDS_DIR / "axis_bank_bid_response_2024_08.pdf",
    "header": "ABC Technologies  |  Response to Axis Bank RFP  |  August 2024",
    "title": "Response to Request for Proposal: Managed Services for Payments and Channels",
    "subtitle": "Submitted to Axis Bank by ABC Technologies Private Limited",
    "meta": [
        "Client: Axis Bank (banking)",
        "Submitted by: ABC Technologies Private Limited, Pune, India",
        "Date of submission: 16 August 2024",
        "Approved by: Priya Sharma (Bid Manager)",
    ],
    "intro": (
        "ABC Technologies is pleased to respond to your request for proposal for managed services covering your payments and digital channels applications. "
        "The answers below follow the order of your RFP. They describe how we would run the service day to day, the commitments we can make and the commercial terms of our offer. "
        "Our commercial and legal answers are specific to this proposal and to the Bank's requirements."
    ),
    "sections": [
        ("Company Overview and Experience", [
            ("Please give an overview of ABC Technologies, including its history, size and banking practice.",
             "ABC Technologies is a Pune-based IT services firm established in 2008 with around 4,200 employees. Our banking practice covers application development, managed services and cloud migration, and we have delivered these services to leading Indian banks for over 15 years. "
             "We operate delivery centres in Pune, Bengaluru and Chennai, with a client office in Mumbai. Our financial services business is supported by dedicated practices for payments, digital channels and data and analytics.", None),
            ("Provide details of your experience with comparable banking customers, including the type of work and the length of the relationship.",
             "We work with public sector, private sector and cooperative banks. The most common engagements are 24x7 application support for payments and channels, digital onboarding, mobile banking and reporting platforms. "
             "Our longest banking relationship has lasted more than ten years and has been extended three times. Typical contracts run for three to five years, with annual reviews of scope, price and service levels.", None),
            ("Can you share references from comparable clients?",
             "Yes, we can share references from banking clients where we ran similar modernisation and support programs. Calls are organised with the client's consent once the shortlisting stage is complete. "
             "Contact details are provided on request. We suggest that the Bank speaks to at least two references, one for application managed services and one for a digital channel build. We will also confirm in advance which projects each reference relates to.", None),
            ("How do you use AI and automation to improve service quality and cost?",
             "We use automation to remove repetitive work, and AI to help people make faster decisions. In run services, the main uses are automatic ticket routing at the L1 desk, suggested fixes from a knowledge base of past incidents, and anomaly detection on payment volumes. "
             "In build work, engineers use AI-assisted code review and test generation. We measure the benefit as hours saved and incidents avoided, and share these figures in the monthly report. "
             "Every AI suggestion is checked by an engineer, and no client data leaves the approved environment.", None),
        ]),
        ("Delivery Methodology and Governance", [
            ("What project delivery approach do you use?",
             "We deliver in agile sprints of two weeks, with a demo and review at the end of each sprint. Run and support activities follow ITIL processes. "
             "The client receives a weekly status report and takes part in a monthly steering meeting. "
             "Work is tracked in Jira and every change is traceable from the request to the release, which makes audits easier for the Bank.", None),
            ("How do you ensure the quality of deliverables before they go live?",
             "Quality is built into each step. Code is reviewed by a second engineer and checked by static analysis. Automated unit and regression tests run on every build, and a dedicated test team carries out functional, performance and security tests in a production-like environment. "
             "No release goes live without a signed-off test report and an approval from the Bank's release board. "
             "After go-live, we monitor the release closely for 48 hours and track defects found in production as a quality indicator.", None),
            ("Describe the governance model and reporting you will provide.",
             "We provide governance at three levels. A weekly operations review covers tickets, releases and risks. A monthly steering committee covers SLA results, financials and the improvement plan. A quarterly executive review looks at strategy and the roadmap. "
             "The monthly report includes SLA results against each target, incident and problem trends, change statistics, risks and issues, and the status of agreed improvements. "
             "Minutes and actions are shared within two working days of every meeting.", None),
        ]),
        ("Team, Transition and Knowledge Transfer", [
            ("Who will work on this project? Describe the team composition and how you manage attrition.",
             "The team is led by a Delivery Manager and a Technical Architect, supported by workstream leads, developers and testers. "
             "A trained bench of engineers is kept ready, so replacements join within 10 working days if someone leaves. "
             "Key roles are named in the contract and cannot be changed without the client's approval. Our annual attrition on managed services accounts is about 11%, and we track it monthly.", None),
            ("How will you transition the service and onboard your team?",
             "We plan an 8-week transition with discovery, knowledge transfer, shadow support and reverse shadow stages. Each application gets a runbook, and a go-live readiness review is held before we take over. "
             "The aim is a hand-over without any service interruption. A transition manager reports progress to the Bank every week, and a risk log covers items such as access, documentation gaps and key person dependency.", None),
            ("How do you transfer knowledge to your team and to the Bank at the end of the contract?",
             "At the start, knowledge moves from the outgoing team to ours through recorded walk-throughs, runbooks and shadowing. At the end of the contract, we do the same in reverse: we hand over updated documentation, the knowledge base, open tickets and the list of known issues, "
             "and our engineers support the incoming team for up to 8 weeks. All documentation belongs to the Bank, and we keep it current throughout the contract.", None),
            ("What training do you provide to keep your team's skills current?",
             "Every engineer completes an average of 48 learning hours a year through a mix of certifications, workshops and online courses. New joiners on the account complete a two-week induction on the Bank's applications and our security rules before they touch production systems. "
             "We also run quarterly knowledge sessions in which senior engineers share lessons from incidents, so that learning spreads across the whole team.", None),
        ]),
        ("Support and Service Levels", [
            ("When is support available and how are issues escalated?",
             "Critical (P1) and high (P2) issues are covered round the clock, every day of the year. Medium and low priority requests are served from 9:00 to 18:00 IST on working days. "
             "Issues are escalated from the L1 desk to L2 engineers, to the Delivery Manager and then to the Head of Delivery. "
             "Each step has a time limit, and the Bank's service owner is informed whenever a P1 incident is escalated.", None),
            ("Define your incident priorities and the response and resolution times for each.",
             "We classify incidents into four priorities based on the effect on the Bank's customers and operations. The targets are shown in the table below. "
             "The resolution target means the service is restored or a workaround is in place; the permanent fix is tracked through problem management. Priorities are agreed with the Bank during transition and can be reviewed at the steering committee if the business impact changes.",
             [["Priority", "Definition", "Response", "Resolution"],
              ["P1", "Critical service down", "15 minutes", "4 hours"],
              ["P2", "Major degradation", "30 minutes", "8 hours"],
              ["P3", "Minor impact", "2 working hours", "3 working days"],
              ["P4", "Request or query", "1 working day", "10 working days"]]),
            ("Describe the service level agreement you propose, including uptime and response times.",
             "We offer 99.9% availability for managed services, measured over each calendar quarter rather than each month. Planned maintenance agreed with the Bank is excluded, up to 6 hours in any month. "
             "P1 incidents get a first response in 15 minutes and a fix within 4 hours, while P2 incidents get a response in 30 minutes and a fix within 8 hours. "
             "Service credits are paid if the targets are missed, calculated each quarter and capped at 8% of the fees for that quarter. We report availability monthly so that any trend is visible before the quarter ends.", None),
        ]),
        ("Security, Privacy and Compliance", [
            ("Is customer data encrypted? Please describe the methods used.",
             "Yes. Data stored on disk and in databases is encrypted using AES-256, and all network traffic uses TLS 1.2 or higher. Keys are held in a hardware-backed key management service and rotated every year. "
             "Only a small named team can access the keys, and every access is logged. Encryption is also applied to backups and to any data copied for testing, which is masked wherever possible.", None),
            ("How is access to our systems and data controlled?",
             "We use role-based access with least privilege, and access rights are reviewed each quarter. Multi-factor authentication is required for remote and administrator access, and administrator sessions are recorded. Leavers lose access within 24 hours. "
             "Access to the Bank's environment is only possible from our secured delivery centres, using managed laptops with disk encryption and endpoint protection. Access reviews are documented and shared with the Bank's information security team on request.", None),
            ("Which information security certifications do you have?",
             "ABC Technologies is certified to ISO 27001. The certification is audited every year by an independent body. A copy of the certificate is available on request. "
             "We also hold a SOC 2 Type II report, and we follow the RBI guidelines on managing risks in outsourcing of IT services. Our delivery centres are inspected during these audits, and we can share a summary of the findings under NDA.", None),
            ("In which country and facility will our data be hosted? How do you comply with data protection law?",
             "Customer data is hosted only in Indian data centres, in Mumbai and Pune. It is not moved outside India unless the client gives written approval. This meets the RBI data localisation rules. "
             "We follow India's Digital Personal Data Protection Act, 2023. We act on the Bank's instructions, use personal data only for the agreed purpose, and delete or return it at the end of the contract.", None),
            ("How do you handle and report security incidents?",
             "A security operations team watches our systems 24x7 and follows a written plan for detecting, containing and recovering from incidents. "
             "The client is told within 4 hours of confirmation when their data is affected, and a formal written notice follows within 24 hours. We provide a root cause report within 5 working days. "
             "Independent penetration tests are carried out twice a year, and critical findings are fixed within 7 days.", None),
        ]),
        ("Backup and Disaster Recovery", [
            ("What is your backup schedule?",
             "Incremental backups run every day and a full backup runs every week. Daily copies are retained for 35 days and monthly full copies are retained for 12 months. We test restoring from backup once every quarter. "
             "Backups are encrypted and stored at a second site, and an alert is raised to the support team if any job fails. Restore test results are included in the monthly service report.", None),
            ("What are your recovery objectives (RTO and RPO) and disaster recovery arrangements?",
             "Our recovery time objective is 4 hours and our recovery point objective is 15 minutes. Production data is replicated continuously to a secondary site and a failover test is done twice a year. Test results are shared with the client. "
             "The disaster recovery plan names the people involved, the order in which systems are restored and the communication steps for the Bank's teams.", None),
            ("How will you test the disaster recovery plan and involve the Bank?",
             "We run a full failover test twice a year and smaller tests, such as restoring a single application, every quarter. The Bank is invited to observe and to take part in the business validation after failover. "
             "Each test has a written plan, a defined success criterion and a report that lists what worked, what did not and the actions with owners and dates.", None),
        ]),
        ("Commercials and Legal", [
            ("Please provide the price for the proposed solution, including annual cost and unit rates.",
             "Our offer for Axis Bank is a fixed price of INR 4.2 crore for the first year, with change requests charged at INR 2,200 per hour for architects, INR 1,400 per hour for senior engineers and INR 900 per hour for engineers. "
             "The prices do not include GST and are valid for 60 days. The fixed price covers the team, 24x7 cover for P1 and P2 incidents, and the governance and reporting described in this response.", None),
            ("Provide your rate card for change requests.",
             "The rate card for Axis Bank is shown below. These hourly rates apply to approved change requests and exclude GST. They are fixed for the first year of the contract, and any later revision requires the Bank's agreement. "
             "For larger work packages we can also offer a fixed price after a short estimation exercise. Rates for specialist skills that are not listed here, such as security testing, are quoted on request.",
             [["Role", "Rate per hour (INR)"],
              ["Architect", "2,200"],
              ["Senior engineer", "1,400"],
              ["Engineer", "900"]]),
            ("What are your commercial terms for invoicing and payment?",
             "We propose invoicing the fixed fee quarterly in advance, with payment due within 45 days of receipt of the invoice. Change requests are invoiced when the work is accepted. "
             "Our price assumes a three-year term with the option to extend by two years. If the Bank ends the contract early, a wind-down fee equal to two months of fees applies, and any prepaid fees for the period after termination are refunded.", None),
            ("State the contract terms for liability, indemnity and termination.",
             "Our liability under the Axis Bank contract is limited to 100% of the annual contract fee, with a higher cap of 150% for data breach claims. We indemnify the client against third-party intellectual property claims. "
             "Either party may terminate with 90 days' written notice. These terms are offered for this proposal and remain subject to the final contract. Any change would need approval from our General Counsel before it is offered.", None),
            ("Will you guarantee a dedicated on-site team at our Mumbai office for the full contract period?",
             "We can place a dedicated on-site team in Mumbai for the full contract period, with team size and working hours to be agreed in the contract. "
             "This is a new commitment that must be approved by the Head of Delivery before it is confirmed. The cost of the on-site team is priced separately from the fixed fee, because on-site staff carry travel and accommodation costs.", None),
        ]),
    ],
}


GLOBEX_BID = {
    "file": PAST_BIDS_DIR / "globex_retail_bid_response_2025_01.pdf",
    "header": "ABC Technologies  |  Response to Globex Retail RFP  |  January 2025",
    "title": "Response to Request for Proposal: Retail Platform and Store Technology Services",
    "subtitle": "Submitted to Globex Retail by ABC Technologies Private Limited",
    "meta": [
        "Client: Globex Retail (retail and e-commerce)",
        "Submitted by: ABC Technologies Private Limited, Pune, India",
        "Date of submission: 20 January 2025",
        "Approved by: Rahul Menon (Senior Bid Manager)",
    ],
    "intro": (
        "Thank you for the opportunity to respond to Globex Retail's request for proposal for the support and evolution of your e-commerce, store and supply chain systems. "
        "Retail technology has its own rhythm, with quiet months followed by trading peaks that cannot be repeated if something goes wrong. "
        "Our answers describe how we plan around that calendar. The pricing and integration answers are specific to Globex Retail."
    ),
    "sections": [
        ("Company Overview and Experience", [
            ("Tell us about your company and your experience with retail clients.",
             "ABC Technologies is an IT services company founded in 2008, with its headquarters in Pune and about 4,200 employees. For retail and e-commerce clients we build commerce platforms, manage supply chain systems and run store IT operations. "
             "Our teams have worked with retailers for over 10 years, and our retail practice has about 600 specialists across Pune, Bengaluru and Chennai.", None),
            ("Do you have references from other retail or e-commerce customers?",
             "We can provide references from retail and e-commerce customers for platform builds and managed operations. Reference calls are arranged by our Bid Manager after the shortlisting stage, with the client's consent. Contact details are shared on request. "
             "We will choose references that have been through at least one full festival trading season with us. We will confirm in advance the scope of each project, so that Globex can speak to the most relevant ones.", None),
            ("How are you using AI in retail technology services?",
             "In retail, we use AI mainly in two places. For operations, anomaly detection on order and payment volumes raises an alert when the numbers drift from the usual pattern for that hour and day. For delivery, AI-assisted testing builds regression packs quickly, which matters when releases are frequent. "
             "We do not use customer data to train public models. If a client wants to try generative AI for product content or customer service, we run a small pilot first, with clear measures of success and the client's approval of data use.", None),
            ("Describe your sustainability and ESG commitments.",
             "ABC Technologies publishes an annual sustainability report and has a board-approved sustainability policy. We design for efficiency, for example by right-sizing cloud capacity and switching off non-production environments outside working hours, which lowers both cost and energy use. "
             "We recycle electronic equipment through certified vendors and run community programmes in digital education. Our supplier code of conduct covers labour practices, ethics and environmental responsibility.", None),
        ]),
        ("Delivery Methodology, Release Planning and Tools", [
            ("Explain your methodology for delivering and releasing software.",
             "Work is planned in two-week agile sprints and each sprint ends with a working demo for the business team. Production support and releases follow ITIL change management, with release windows planned around the retail trading calendar. "
             "Status is reported weekly and reviewed with the client every month. Each release has a rollback plan that is tested before the release goes live.", None),
            ("How will you plan changes and releases around peak trading periods?",
             "We agree a trading calendar with Globex Retail at the start of each year. From four weeks before a major sale until one week after it, we freeze changes except for urgent fixes that the business approves. "
             "Before the freeze, we run load tests at 150% of last year's peak, review capacity and check every integration. During the peak:\n"
             "- A command centre runs with the Globex business team around the clock.\n"
             "- Engineers for the storefront, payments and inventory are on call.\n"
             "- Dashboards show orders, payments and stock updates every minute.", None),
            ("What governance and reporting will Globex Retail receive?",
             "The Delivery Manager sends a weekly status report and meets the Globex service owner every week. A monthly review covers service levels, incidents, financials and the improvement plan. "
             "Before and after each peak season we hold a joint planning session and a lessons-learned review. All reports use the same dashboards, so figures reconcile from week to week. Minutes and actions are shared within two working days of each meeting.", None),
            ("What tools do you use to track work and to monitor the platform?",
             "We use Jira and Confluence for work and documentation, and ServiceNow for tickets. Application and infrastructure monitoring uses Splunk and Grafana, with synthetic checks that place a test order every few minutes and alert us if the journey breaks. "
             "Globex Retail gets read access to the dashboards. During peak season, the dashboards add business measures such as orders per minute and payment success rate.", None),
        ]),
        ("Store Systems and Peak-Season Support", [
            ("How will you support point-of-sale (POS) systems in our stores?",
             "We support POS applications, store servers and the link to head-office systems. A central help desk takes calls from store managers, and remote tools fix most issues without a visit. "
             "For hardware problems we coordinate with the store's field service partner. Typical POS tickets, such as a failed sync or a payment terminal error, are fixed within 2 hours during store hours. "
             "POS software updates are tested in a pilot store, then rolled out in waves outside trading hours.", None),
            ("What additional support do you offer during peak trading seasons?",
             "During peak trading, such as the festival sale season from October to January, we add capacity and cover. We staff a command centre, extend L1 and L2 cover to 24x7 for all priorities, and keep senior engineers on call. "
             "P3 incidents are handled within 4 hours instead of the normal working-day target. Peak support is planned together with Globex Retail six weeks before each season, and the extra cost is shown in the proposal.", None),
            ("How does your solution connect to our e-commerce and inventory systems?",
             "For Globex Retail we connected the solution to their e-commerce storefront and warehouse inventory system through REST APIs and a message queue. Stock levels are synchronised every 5 minutes. "
             "The integration was load tested for the festival sale peak. Failed messages are retried and then moved to a review queue, and an alert goes to the support team if the delay between systems exceeds 15 minutes.", None),
        ]),
        ("Team, Transition and Knowledge Transfer", [
            ("How is your team organised, and what happens if a team member leaves?",
             "A Delivery Manager and a Technical Architect lead each engagement, supported by workstream leads, developers and testers. We maintain a trained bench, and replacements for a departing engineer start within 10 working days. "
             "Handover notes are required before any team member rolls off. For retail accounts we avoid changing key people in the two months before a peak season. Engineers who are new to the account shadow an experienced colleague for their first two weeks.", None),
            ("How would you take over our existing services and get the team started?",
             "We run an 8-week transition that moves through discovery, knowledge transfer, shadow support and reverse shadow. A runbook is written for each system, and go-live is approved at a readiness review. "
             "We avoid starting the cutover during the festival sale season, and will agree the start date with Globex Retail so that the shadow stages run in a quiet period.", None),
        ]),
        ("Support and Service Levels", [
            ("What hours of support do you provide and who do we escalate to?",
             "We provide 24x7 support for P1 and P2 incidents, and 9:00 to 18:00 IST support for P3 and P4 requests on working days. Escalation runs from L1 to L2, then the Delivery Manager, then the Head of Delivery. "
             "During peak trading, all priorities are covered 24x7, as described in our peak-season answer. Store managers can call or log tickets by chat, and every ticket gets an acknowledgement with a reference number.", None),
            ("What uptime and incident response commitments do you make?",
             "Our standard commitment is 99.9% monthly availability. We respond to P1 incidents within 15 minutes and resolve them within 4 hours, and respond to P2 incidents within 30 minutes and resolve them within 8 hours. Service credits apply for missed targets, up to 10% of the monthly fee. "
             "Planned maintenance is scheduled outside store trading hours and excluded from the availability figure.", None),
        ]),
        ("Security, Privacy and Compliance", [
            ("Describe the encryption used to protect customer and payment data.",
             "Stored data is encrypted with AES-256 and data moving across networks uses TLS 1.2 or higher. Keys are kept in a hardware-backed key management service and rotated every 12 months. "
             "Payment card data is handled only in systems that are separated from the rest of the environment. Encryption keys are never stored with the data they protect, and backups follow the same encryption standards.", None),
            ("What controls do you use to manage who can access our systems?",
             "Access follows the least-privilege principle with role-based permissions that are reviewed every quarter. Multi-factor authentication is required for remote and privileged accounts, and privileged sessions are recorded. "
             "Access is revoked within 24 hours of a person leaving the project. Store staff accounts are managed by Globex, and we only manage the administrator accounts of the systems we support. Access reviews are documented and shared with Globex on request.", None),
            ("Please list your certifications and compliance standards.",
             "ABC Technologies holds ISO 27001 and SOC 2 Type II certifications, and both are audited every year by independent auditors. For retail clients that handle card data, we also support PCI DSS compliance of the systems we manage. "
             "Certificates are provided under NDA. Where Globex needs evidence for its own audits, we provide the latest audit summaries and answer the auditors' questions.", None),
            ("Can you confirm where our data will be kept and processed?",
             "Customer data is stored and processed in Indian data centres in Mumbai and Pune. We do not move data outside India without written approval from the client. "
             "If the client needs a region outside India, this is reviewed as a separate commitment. Customer personal data is handled in line with the Digital Personal Data Protection Act, 2023. Backups and disaster recovery copies are also kept in India.", None),
            ("What is your process when a security incident happens?",
             "Our security operations team monitors systems 24x7 and works to a written plan that covers detection, containment, investigation and recovery. "
             "We inform the client within 4 hours after an incident that affects their data is confirmed, and follow with a formal written notice within 24 hours. A full root cause report follows within 5 working days. Independent penetration tests are carried out twice a year, and critical findings are fixed within 7 days.", None),
        ]),
        ("Backup and Disaster Recovery", [
            ("How often do you take backups of our data?",
             "Daily incremental backups and weekly full backups are taken for all managed systems. Daily backups are stored for 35 days and monthly backups for 12 months. "
             "A restore test is carried out each quarter to prove the backups work. Before every major sale, we take an extra full backup of the order and inventory databases. Backup results are included in the monthly service report.", None),
            ("What is your disaster recovery capability? Please give RTO and RPO figures.",
             "We design for a recovery time of 4 hours and a recovery point of 15 minutes. Data is replicated continuously to a secondary site, and we test failover twice a year. "
             "For retail platforms we also plan a DR test outside the peak trading season, so that a test never puts a sale at risk. Test results, including the time taken against the 4-hour target, are shared with Globex.", None),
        ]),
        ("Commercials and Legal", [
            ("What are the costs of your proposal, including licences, services and rates?",
             "The proposal for Globex Retail is a fixed price of INR 2.9 crore for the first year, plus INR 35 lakh per year for managed support. "
             "Change requests are charged at INR 1,300 per hour for senior engineers and INR 850 per hour for engineers. Prices exclude GST and are valid for 60 days. "
             "Peak-season command centre support is included for two seasons a year.", None),
            ("What invoicing and payment terms do you propose?",
             "The fixed price is invoiced monthly in arrears, and managed support is invoiced quarterly. Payment is due within 30 days of a correct invoice. "
             "Change requests are invoiced on acceptance. We have not included any charge for peak-season staffing beyond the two seasons in the proposal, and any further season would be agreed in advance. Disputed amounts are handled through the governance meetings, and the undisputed part is paid on time.", None),
            ("What liability and warranty terms will apply to this contract?",
             "Our liability for Globex Retail is capped at 100% of the annual contract value, and the cap is 150% for data protection breaches. We give a 90-day warranty on delivered software and fix defects at no extra charge during that time. "
             "Indirect losses such as lost sales are excluded. These terms apply to this contract only and remain subject to the final contract negotiation.", None),
        ]),
    ],
}

BIDS = [ICICI_BID, AXIS_BID, GLOBEX_BID]


# ============================================================================
# CONTENT 2: COMPANY DOCUMENTS (policies and fact sheets)
# Each document is a title block plus a list of blocks (see the top of this file).
# ============================================================================

def document_control(owner: str, version: str) -> tuple:
    """The small 'document control' table that real policies carry at the top."""
    return ("table", [
        ["Document owner", "Version", "Effective date", "Next review"],
        [owner, version, "1 June 2025", "1 June 2026"],
    ])


def company_meta(classification: str) -> list[str]:
    return [COMPANY + ", Pune, India", "Effective date: 1 June 2025", f"Classification: {classification}"]


COMPANY_PROFILE = {
    "file": COMPANY_DOCS_DIR / "company_profile.pdf",
    "header": "ABC Technologies  |  Company Profile  |  June 2025",
    "title": "Company Profile",
    "subtitle": "Who we are, what we do and how we work",
    "meta": company_meta("Public, may be shared with clients"),
    "blocks": [
        ("p", "This profile gives clients and partners a short, factual picture of ABC Technologies. It is maintained by the Corporate Communications team and reviewed every year. "
              "Figures are as of 1 June 2025."),
        document_control("Corporate Communications", "3.2"),
        ("h1", "1. About ABC Technologies"),
        ("p", "ABC Technologies is an IT services company founded in 2008 and headquartered in Pune, India. We have about 4,200 employees across Pune, Bengaluru, Chennai and Mumbai. "
              "We help banks, insurers and retailers build, run and modernise the applications their business depends on. Our work is a mix of application development, managed services and cloud migration."),
        ("p", "We are a services company, not a product company. This lets us recommend the technology that fits the client's need, and we measure ourselves by service levels and client renewals rather than by licence sales."),
        ("h1", "2. Company at a Glance"),
        ("table", [
            ["Item", "Detail"],
            ["Founded", "2008"],
            ["Headquarters", "Pune, India"],
            ["Employees", "About 4,200"],
            ["Offices", "Pune, Bengaluru, Chennai and Mumbai"],
            ["Delivery centres", "Pune, Bengaluru and Chennai"],
            ["Industries", "Banking and financial services, retail and e-commerce, insurance"],
            ["Certifications", "ISO 27001 and SOC 2 Type II"],
            ["Service uptime commitment", "99.9% monthly availability for managed services"],
        ]),
        ("h1", "3. What We Do"),
        ("bullets", [
            "Application development: new digital channels, platforms and integrations, built in agile sprints.",
            "Managed services: 24x7 application support, incident, problem and release management under ITIL.",
            "Cloud migration: assessment, planning and move of applications to cloud, with data kept in India unless the client agrees otherwise.",
            "Quality engineering: automated testing, performance testing and release assurance.",
            "Data and analytics: reporting platforms, data pipelines and dashboards for business teams.",
        ]),
        ("h1", "4. Banking and Financial Services"),
        ("p", "Banking is our largest practice. For more than 15 years we have worked with banks and financial institutions on payments, digital channels, card operations, onboarding and regulatory reporting. "
              "About 1,400 of our people work on banking and financial services accounts, and we serve more than 20 banks and financial institutions in India."),
        ("p", "Banking clients value three things from us: a stable team that knows their systems, service levels that are reported honestly each month, and compliance with Indian banking regulation. "
              "We follow the RBI guidelines on outsourcing of IT services and keep banking data in India."),
        ("h1", "5. Retail and E-commerce"),
        ("p", "For more than 10 years we have also supported retailers. Our retail practice has about 600 specialists who build commerce platforms, manage supply chain and inventory systems and run store technology such as point-of-sale systems. "
              "Retail work is seasonal, so we plan releases, capacity and extra support around the client's trading calendar and festival sale peaks."),
        ("h1", "6. People and Culture"),
        ("p", "Our strength is the people who run client services every day. Engineers complete an average of 48 learning hours a year, and a trained bench of engineers allows us to replace a leaver on a client account within 10 working days. "
              "Annual attrition on our managed services accounts has been about 11%."),
        ("bullets", [
            "Every delivery team has a named Delivery Manager who is accountable for the account.",
            "Engineers rotate across projects only with the client's agreement on key roles.",
            "A diversity hiring plan and mentoring programmes support women in technology roles.",
        ]),
        ("h1", "7. Quality, Security and Governance"),
        ("p", "ABC Technologies is certified to ISO 27001 and holds a SOC 2 Type II report. Both are audited every year by independent auditors. "
              "Delivery follows agile practices for build work and ITIL for run services, and every account reports service levels to the client every month. "
              "Our code of conduct, anti-bribery policy and whistle-blower channel apply to all employees and suppliers."),
        ("h1", "8. Innovation and AI"),
        ("p", "Our innovation lab in Pune works with delivery teams on practical uses of AI, such as AI-assisted test generation, anomaly detection on logs and automatic suggestion of ticket priority. "
              "AI outputs are always reviewed by an engineer. Client data is never used to train public AI models."),
        ("h1", "9. Sustainability and Community"),
        ("p", "We publish an annual sustainability report. Our offices use energy-efficient systems, we recycle electronic waste through certified vendors, and our community programme funds digital skills training for students. "
              "Our supplier code of conduct asks suppliers to meet the same standards on ethics, labour and the environment."),
        ("h1", "10. Contact"),
        ("p", "For commercial enquiries, please contact the Bid Management team at bids@abctechnologies-example.com. "
              "Registered office: ABC Technologies Private Limited, Hinjewadi, Pune, Maharashtra, India."),
    ],
}


SECURITY_DOC = {
    "file": COMPANY_DOCS_DIR / "information_security_and_compliance.pdf",
    "header": "ABC Technologies  |  Information Security and Compliance  |  June 2025",
    "title": "Information Security and Compliance",
    "subtitle": "How ABC Technologies protects client data and which standards we meet",
    "meta": company_meta("Internal, shareable with clients under NDA"),
    "blocks": [
        ("p", "This document describes the security controls that apply to every client engagement at ABC Technologies, and the certifications and regulations we comply with. "
              "It is owned by the Chief Information Security Officer (CISO). Client contracts may add controls on top of this baseline."),
        document_control("Chief Information Security Officer", "4.0"),
        ("h1", "1. Certifications and Compliance"),
        ("table", [
            ["Standard or rule", "Status", "How it is checked"],
            ["ISO 27001 (information security management)", "Certified", "Annual surveillance audit by an independent body"],
            ["SOC 2 Type II", "Report available under NDA", "Annual audit by an independent firm"],
            ["RBI guidelines on IT outsourcing", "Followed for banking clients", "Client audits and internal reviews"],
            ["PCI DSS", "Supported for card data in systems we manage", "Client's assessor"],
            ["Digital Personal Data Protection Act, 2023", "Followed", "Internal privacy audit, see our Data Privacy document"],
        ]),
        ("p", "Certificates and audit summaries are shared on request under a non-disclosure agreement. Clients may audit our delivery centres once a year with 30 days' notice, and more often after a serious incident."),
        ("h1", "2. Encryption"),
        ("p", "Data is encrypted at rest and in transit as a standard control:"),
        ("bullets", [
            "At rest: disks, databases and backups are encrypted with AES-256.",
            "In transit: all network traffic uses TLS 1.2 or higher. Older protocols are disabled.",
            "Keys: encryption keys are kept in a hardware-backed key management service, rotated every 12 months and accessible only to a small named group. Every key use is logged.",
        ]),
        ("h1", "3. Access Control and Multi-Factor Authentication"),
        ("p", "Access is granted on a least-privilege basis through role-based access control. Requests need approval from the client's service owner and our Delivery Manager. Access rights are reviewed every quarter."),
        ("bullets", [
            "Multi-factor authentication (MFA) is mandatory for all remote access and for every privileged or administrator account.",
            "Privileged sessions are recorded and the recordings are kept for 12 months.",
            "Shared accounts are not allowed. Service accounts have owners and are rotated.",
            "Access is removed within 24 hours when a person leaves the project or the company.",
        ]),
        ("h1", "4. Secure Development and Change"),
        ("p", "All code is reviewed by a second engineer and scanned by static analysis tools for security flaws and weak libraries. Open-source components are checked against a database of known vulnerabilities on every build. "
              "Production changes follow ITIL change management with an approval and a rollback plan. Developers work in separate environments, and production data is not used for testing unless it is masked."),
        ("h1", "5. Vulnerability Management and Penetration Testing (VAPT)"),
        ("p", "Vulnerability scans run every month on all systems in scope. Independent vulnerability assessment and penetration testing (VAPT) is carried out twice a year by an external, CERT-In empanelled auditor, and after any major release. "
              "Critical findings are fixed within 7 days, high findings within 30 days. Summary reports are shared with clients on request."),
        ("h1", "6. Monitoring and Incident Response"),
        ("p", "Our security operations centre (SOC) monitors systems 24x7. Incidents follow a written plan with four steps: detection, containment, investigation and recovery."),
        ("table", [
            ["Step", "What happens", "Target"],
            ["Alert", "The client is alerted after we confirm an incident that affects their data", "Within 4 hours of confirmation"],
            ["Formal notification", "A written notification states what happened, what data is involved and what we have done", "Within 24 hours of confirmation"],
            ["Root cause report", "Findings, fixes and actions to prevent a repeat", "Within 5 working days"],
        ]),
        ("p", "Incident notification terms in a client contract may be stricter than this baseline, but any commitment shorter than 24 hours for formal notification must be approved by the CISO and Legal before it is agreed."),
        ("h1", "7. People, Devices and Premises"),
        ("bullets", [
            "Background checks are completed before an employee joins a client account.",
            "Every employee completes security awareness training at joining and every year, with phishing tests each quarter.",
            "Laptops are managed, with full-disk encryption and endpoint protection. Removable media are blocked.",
            "Delivery centres have badge access, visitor logs, CCTV and clean-desk rules. Work for client accounts is done only from these secured centres or from approved, protected remote connections.",
        ]),
        ("h1", "8. Suppliers and Sub-processors"),
        ("p", "Suppliers that handle client data are assessed before use and again every year. A list of sub-processors is part of each client contract, and changes need the client's prior approval."),
    ],
}


BACKUP_DR_DOC = {
    "file": COMPANY_DOCS_DIR / "backup_and_disaster_recovery.pdf",
    "header": "ABC Technologies  |  Backup and Disaster Recovery  |  June 2025",
    "title": "Backup and Disaster Recovery",
    "subtitle": "Standard backup, recovery objectives and disaster recovery testing",
    "meta": company_meta("Internal, shareable with clients"),
    "blocks": [
        ("p", "This document describes the standard backup and disaster recovery (DR) arrangements for the managed services ABC Technologies runs for clients. "
              "Where a client needs different objectives, the difference is agreed in the contract and may change the price."),
        document_control("Head of Infrastructure Services", "2.5"),
        ("h1", "1. Backup Standard"),
        ("p", "Every managed system is protected by the following backup schedule:"),
        ("table", [
            ["Backup type", "Frequency", "Retention", "Storage"],
            ["Incremental", "Every day", "35 days", "Encrypted, second site"],
            ["Full", "Every week", "5 weeks", "Encrypted, second site"],
            ["Monthly full copy (first full backup of each month)", "Every month", "12 months", "Encrypted, second site"],
        ]),
        ("p", "Backups are encrypted with AES-256, stored away from the production systems and protected against deletion by a retention lock. Backup jobs are monitored, and a failed job creates a ticket that must be fixed the same day."),
        ("h1", "2. Restore Testing"),
        ("p", "A restore test is performed every quarter. Each test restores a sample of systems to a separate environment, checks that data is complete and readable, and records the time taken. "
              "The results are shared with the client in the quarterly review, and any failed test is repeated within 14 days after the cause is fixed."),
        ("h1", "3. Recovery Objectives"),
        ("p", "Our standard recovery objectives for production systems are:"),
        ("bullets", [
            "Recovery time objective (RTO): 4 hours. This is the maximum time to restore the service after a disaster is declared.",
            "Recovery point objective (RPO): 15 minutes. This is the maximum amount of recent data that could be lost.",
        ]),
        ("p", "Stricter objectives, for example an RTO of one hour, need extra infrastructure and are treated as a separate commercial request that requires approval from the Head of Delivery."),
        ("h1", "4. How Disaster Recovery Works"),
        ("p", "Production data is replicated continuously to a secondary site that is in a different seismic zone and on a different power grid from the primary site. "
              "The secondary site holds standby servers and network capacity that are sized for the production workload."),
        ("bullets", [
            "Detection: monitoring raises an alert and the incident manager checks whether the primary site can be recovered quickly.",
            "Decision: the Delivery Manager and the client's service owner decide whether to declare a disaster.",
            "Failover: the DR team moves services to the secondary site by following a tested runbook, in the order agreed with the client.",
            "Validation: the client's business teams confirm that key transactions work.",
            "Failback: when the primary site is stable, services move back in a planned window.",
        ]),
        ("h1", "5. Disaster Recovery Testing"),
        ("p", "A failover test is carried out twice a year. The client is invited to observe and to take part in the business validation. "
              "Smaller tests, such as restoring a single application, are done every quarter. Joint drills with the client's own teams can be added at the client's request, and the schedule is agreed in the governance meetings."),
        ("p", "After each test we share a report with the result against the RTO and RPO, the problems found, and the actions with owners and dates. The DR plan is updated within 30 days of every test."),
        ("h1", "6. Roles and Communication"),
        ("table", [
            ["Role", "Responsibility in a disaster"],
            ["Incident manager", "Runs the response and keeps a timeline"],
            ["Delivery Manager", "Single point of contact for the client and decides on failover together with the client"],
            ["DR lead", "Executes the failover runbook"],
            ["Communications lead", "Updates the client and internal teams every 30 minutes until recovery"],
        ]),
        ("h1", "7. Limits"),
        ("p", "These objectives cover the services ABC Technologies operates. They do not cover systems run by the client or by third parties, and they assume that the client's own network links and dependencies are available."),
        ("h1", "8. Protection Against Ransomware"),
        ("p", "Backups are a main defence against ransomware, so they are protected separately from production. Backup copies are written to storage that cannot be changed or deleted during the retention period, "
              "and backup administrator accounts are separate from the accounts used for daily operations and need multi-factor authentication. A monthly copy is also kept offline. "
              "The quarterly restore test includes a restore from the offline copy, so that we know it can be used."),
        ("h1", "9. Reporting to the Client"),
        ("bullets", [
            "Monthly: backup success rate, failed jobs and how quickly each was fixed.",
            "Quarterly: restore test results with the time taken for each system.",
            "After each DR test: a report with the achieved recovery time and recovery point, compared with the 4-hour and 15-minute objectives.",
            "After any real disaster declaration: a full report within 5 working days.",
        ]),
        ("h1", "10. What We Need From the Client"),
        ("p", "To meet these objectives, the client confirms which systems are business critical, approves the failover order and nominates a person who can decide on failover at any hour. "
              "The client also keeps its own network links to the secondary site available, and takes part in at least one test each year."),
    ],
}


STANDARD_SLA_DOC = {
    "file": COMPANY_DOCS_DIR / "standard_service_levels.pdf",
    "header": "ABC Technologies  |  Standard Service Levels  |  June 2025",
    "title": "Standard Service Levels",
    "subtitle": "Support hours, incident priorities, response and resolution times, and availability",
    "meta": company_meta("Internal, shareable with clients"),
    "blocks": [
        ("p", "This document sets out the standard service levels that ABC Technologies offers for managed services. They are the starting point for every proposal. "
              "A client contract can change them, but any change must be approved by the Head of Delivery."),
        document_control("Head of Service Delivery", "3.0"),
        ("h1", "1. Support Hours"),
        ("bullets", [
            "Priority 1 (P1) and Priority 2 (P2) incidents: 24 hours a day, every day of the year.",
            "Priority 3 (P3) and Priority 4 (P4) incidents and requests: 9:00 to 18:00 IST on working days.",
            "Requests logged outside these hours are picked up at the start of the next working day.",
        ]),
        ("h1", "2. Incident Priorities and Targets"),
        ("p", "Priority is set when the ticket is logged, using the effect on the client's business and the number of users affected. The service desk may change it as more is learned."),
        ("table", [
            ["Priority", "Definition", "Response time", "Resolution time", "Update frequency"],
            ["P1 (critical)", "Service is down or customers cannot complete key transactions", "15 minutes", "4 hours", "Every 30 minutes"],
            ["P2 (high)", "Major function is degraded, a workaround may exist", "30 minutes", "8 hours", "Every 2 hours"],
            ["P3 (medium)", "Minor function is affected, most users unaffected", "2 working hours", "3 working days", "Daily"],
            ["P4 (low)", "Request for information or small change", "1 working day", "10 working days", "On completion"],
        ]),
        ("p", "Response time is the time from logging the ticket to the first reply by a qualified engineer. Resolution means the service is restored or a workaround is in place. The clock stops while we wait for information or an action from the client."),
        ("h1", "3. Availability"),
        ("p", "Our standard commitment is 99.9% availability each calendar month for the services we manage. This allows about 43 minutes of unplanned downtime in a 30-day month. "
              "Planned maintenance that has been agreed in advance with the client is not counted as downtime."),
        ("p", "Availability = (total minutes in the month, minus planned maintenance, minus minutes of downtime) divided by (total minutes in the month minus planned maintenance). Higher availability targets, such as 99.99%, are not part of our standard offer and need a separate technical and commercial assessment."),
        ("h1", "4. Service Credits"),
        ("table", [
            ["Monthly availability", "Service credit (share of the monthly service fee)"],
            ["99.9% or higher", "None"],
            ["99.5% to below 99.9%", "2%"],
            ["99.0% to below 99.5%", "5%"],
            ["Below 99.0%", "10%"],
        ]),
        ("p", "Credits are deducted from the next invoice. The total credit in a month is capped at 10% of the monthly service fee. Credits are the client's remedy for missing the availability target, unless the contract says otherwise."),
        ("h1", "5. Escalation"),
        ("p", "Incidents that miss a target, or that the client is not satisfied with, are escalated in this order: the L1 service desk, L2 engineers, the Delivery Manager, and finally the Head of Delivery. "
              "For P1 incidents the Delivery Manager is informed at the start and the Head of Delivery is informed if the incident is still open after 2 hours. Names and phone numbers are agreed during transition and reviewed every quarter."),
        ("h1", "6. Reporting"),
        ("bullets", [
            "A weekly status report with open tickets, ageing and risks.",
            "A monthly service report with availability, response and resolution results against each target, trends and the improvement plan.",
            "A root cause report within 5 working days for every P1 incident and every incident that repeats.",
        ]),
        ("h1", "7. Exclusions"),
        ("p", "Service levels do not apply to downtime caused by the client or its other suppliers, by events beyond reasonable control, by changes the client has asked us to make against our advice, or by systems that are outside the agreed scope."),
        ("h1", "8. Planned Maintenance"),
        ("p", "Planned maintenance is agreed with the client in advance and is not counted as downtime. We give at least 5 working days' notice, schedule the work outside the client's business hours, "
              "and keep the total to no more than 6 hours in a month unless the client agrees otherwise. Emergency maintenance, such as a security patch, is announced as early as possible and counts as downtime if it affects the service."),
        ("h1", "9. Service Requests"),
        ("p", "Routine requests are handled as P4 tickets. Typical targets are shown below. Requests that need a change to production follow the change process and may take longer."),
        ("table", [
            ["Request type", "Target"],
            ["New user access or access change", "1 working day"],
            ["Report or data extract", "3 working days"],
            ["Minor configuration change", "5 working days"],
            ["Small enhancement (under 40 hours of effort)", "Estimate in 5 working days, delivery agreed with the client"],
        ]),
        ("h1", "10. Review of Service Levels"),
        ("p", "Service levels are reviewed at the monthly steering committee. If a target is missed twice in a row, the Delivery Manager prepares a recovery plan within 10 working days. "
              "Once a year, the client and ABC Technologies review whether the targets still fit the business, and any change is agreed in writing."),
    ],
}


DELIVERY_METHODOLOGY_DOC = {
    "file": COMPANY_DOCS_DIR / "delivery_methodology.pdf",
    "header": "ABC Technologies  |  Delivery Methodology  |  June 2025",
    "title": "Delivery Methodology",
    "subtitle": "How we plan, build, release and run client services",
    "meta": company_meta("Internal, shareable with clients"),
    "blocks": [
        ("p", "ABC Technologies uses one delivery framework for all clients. Build and change work follows agile practices. Run and support work follows ITIL. "
              "This document describes the framework, the governance that goes with it and the tools we use."),
        document_control("Head of Delivery Excellence", "3.4"),
        ("h1", "1. Agile Delivery"),
        ("p", "Work is planned and delivered in two-week sprints. Before the first sprint, the Delivery Manager and the client agree a release plan and a backlog of work in priority order."),
        ("table", [
            ["Ceremony", "When", "Who takes part", "Result"],
            ["Sprint planning", "First day of the sprint", "Team and client product owner", "Agreed sprint goal and backlog"],
            ["Daily stand-up", "Every day, 15 minutes", "Team", "Blockers found early"],
            ["Sprint review (demo)", "Last day of the sprint", "Team and client business users", "Working software shown and feedback captured"],
            ["Retrospective", "After the review", "Team", "Improvements for the next sprint"],
        ]),
        ("p", "Every item has acceptance criteria that the client agrees before work starts. Work is done only when it has passed review, testing and the client's acceptance."),
        ("h1", "2. ITIL for Run Services"),
        ("p", "Managed services follow ITIL practices for the processes that matter most to day-to-day operations:"),
        ("bullets", [
            "Incident management: restore service quickly, using the priorities and targets in our Standard Service Levels document.",
            "Problem management: find and fix the root cause of repeated or serious incidents.",
            "Change management: every production change has a request, risk check, approval and rollback plan.",
            "Release management: releases are scheduled in agreed windows, with release notes and post-release monitoring for 48 hours.",
            "Knowledge management: runbooks and known-error articles are kept current in a shared knowledge base.",
        ]),
        ("h1", "3. Governance and Reporting"),
        ("p", "Each engagement has three levels of governance. The same dashboards are used at every level, so numbers reconcile from week to week."),
        ("table", [
            ["Level", "Frequency", "Attendees", "Topics"],
            ["Operations review", "Weekly", "Delivery Manager and client service owner", "Status report, tickets, releases, risks"],
            ["Steering committee", "Monthly", "Delivery Manager, Head of Delivery, client sponsors", "SLA results, financials, improvement plan"],
            ["Executive review", "Quarterly", "Senior leaders from both sides", "Strategy, roadmap, relationship"],
        ]),
        ("p", "The weekly status report and the monthly service report are described in the Standard Service Levels document. Minutes and actions are shared within two working days of every meeting."),
        ("h1", "4. Quality Assurance"),
        ("p", "Quality checks run at every step: peer code review, static analysis, automated unit and regression tests on every build, and functional, performance and security testing in a production-like environment. "
              "A release needs a signed test report and the client's release approval. Defects found in production are counted and reviewed each month as a quality indicator."),
        ("h1", "5. Tools"),
        ("table", [
            ["Purpose", "Tool"],
            ["Planning and tracking work", "Jira"],
            ["Documentation and knowledge base", "Confluence"],
            ["Incident, change and problem tickets", "ServiceNow (or the client's own ITSM tool)"],
            ["Source code and build pipelines", "Git and Jenkins"],
            ["Code quality and security scanning", "SonarQube"],
            ["Monitoring and dashboards", "Splunk and Grafana"],
        ]),
        ("p", "Clients receive read access to dashboards and tickets so that they can follow the work in real time."),
        ("h1", "6. Team Model"),
        ("p", "Each engagement has a Delivery Manager who is accountable for the account, a Technical Architect, team leads for each workstream, developers and testers, and an L1 and L2 support team for run services. "
              "A trained bench of engineers allows a leaver to be replaced within 10 working days. Key roles are named in the contract."),
        ("h1", "7. Use of AI in Delivery"),
        ("p", "Delivery teams use AI to speed up routine work: generating test cases, reviewing code, suggesting ticket categories and finding unusual patterns in logs. "
              "Engineers always review AI output before it is used. Client data is never used to train public AI models, and generative AI is used on client data only with the client's written approval and inside an isolated environment."),
        ("h1", "8. Continuous Improvement"),
        ("p", "Every account keeps an improvement plan that is reviewed at the monthly steering committee. Items come from retrospectives, problem reviews, client feedback and a yearly satisfaction survey. "
              "We track the benefit of each item, for example tickets avoided or hours saved, and report it to the client."),
    ],
}


DATA_PRIVACY_DOC = {
    "file": COMPANY_DOCS_DIR / "data_privacy_and_data_residency.pdf",
    "header": "ABC Technologies  |  Data Privacy and Data Residency  |  June 2025",
    "title": "Data Privacy and Data Residency",
    "subtitle": "How we handle personal data and where client data is kept",
    "meta": company_meta("Internal, shareable with clients"),
    "blocks": [
        ("p", "This document explains how ABC Technologies handles personal data on behalf of clients, which privacy laws we follow, and where client data is stored and processed. "
              "It is owned by our Data Protection Officer (DPO)."),
        document_control("Data Protection Officer", "2.2"),
        ("h1", "1. Our Role"),
        ("p", "In most engagements the client decides why and how personal data is used, and ABC Technologies processes it on the client's behalf and on the client's written instructions. "
              "We use personal data only for the agreed services, and never for our own purposes or for training AI models."),
        ("h1", "2. Laws and Standards We Follow"),
        ("table", [
            ["Law or standard", "How we apply it"],
            ["Digital Personal Data Protection (DPDP) Act, 2023, India", "Applies to all personal data of individuals in India. We process data only for the agreed purpose, support the client in answering individuals' rights requests, and report personal data breaches."],
            ["General Data Protection Regulation (GDPR), EU and UK", "Applies when a client sends us personal data of individuals in the EU or UK. Standard data processing terms and approved transfer safeguards are used."],
            ["RBI data localisation rules", "Payment and banking data is stored only in India."],
            ["ISO 27001", "Security controls that protect personal data, see our Information Security document."],
        ]),
        ("h1", "3. Data Residency"),
        ("p", "Client data is stored and processed only in Indian data centres, in Mumbai and Pune. Data stays in India unless the client agrees otherwise in writing. "
              "This is our standard position and it meets the RBI data localisation requirements for banking and payment data."),
        ("bullets", [
            "Engineers who are located outside India are not given access to production data.",
            "Backups and disaster recovery copies are also kept in India.",
            "If a client needs a region outside India, for example to meet a rule in another country, we review it as a separate commitment. It needs approval from the Head of Delivery, the DPO and Legal, and it may change the price.",
        ]),
        ("h1", "4. Sub-processors"),
        ("p", "A list of the sub-processors that may handle client data, such as the data centre operator, is part of each client contract. We sign data protection terms with every sub-processor, assess them every year and tell the client in advance of any change. The client may object to a new sub-processor."),
        ("h1", "5. Data Minimisation and Retention"),
        ("bullets", [
            "We ask only for the data we need for the service, and mask personal data in test environments wherever possible.",
            "Personal data is kept for as long as the contract needs it, and not longer.",
            "At the end of the contract we return the data in an agreed format, and delete all copies, including backups, within 60 days. A certificate of deletion is provided on request.",
        ]),
        ("h1", "6. Rights of Individuals"),
        ("p", "If we receive a request from an individual, such as a request for access or correction, we pass it to the client within 2 working days and do not respond ourselves unless the client asks us to. We help the client to answer within the legal time limit."),
        ("h1", "7. Personal Data Breaches"),
        ("p", "Our incident process is described in the Information Security and Compliance document. For incidents that involve personal data, the client is alerted within 4 hours of our confirming the incident and receives a formal written notification within 24 hours, with the information the client needs to meet its own legal duty to report to the regulator."),
        ("h1", "8. Transfers Outside India"),
        ("p", "Transfers outside India happen only with the client's written approval, and only under a contract that gives the data the same level of protection. We keep a record of every approved transfer. The DPDP Act allows transfers except to countries that the Government of India restricts, and we check the current list before any transfer."),
        ("h1", "9. Governance"),
        ("p", "The DPO reports to the Chief Information Security Officer and the Board. All employees complete privacy training every year. We run an internal privacy audit once a year and share a summary with clients on request."),
        ("h1", "10. Privacy by Design"),
        ("p", "New work that handles personal data starts with a short privacy review. The review asks what data is needed, who can see it, how long it is kept and how it is protected. "
              "Where the risk is high, for example when large volumes of sensitive data are involved, a fuller privacy impact assessment is carried out with the client before work begins."),
        ("h1", "11. Requests From Authorities"),
        ("p", "If a court or authority asks us for client data, we do not disclose it without telling the client first, unless the law forbids it. We send the request to the client and Legal, and we release only the data the law requires."),
        ("h1", "12. Summary of Standard Positions"),
        ("table", [
            ["Topic", "Standard position"],
            ["Data location", "India only (Mumbai and Pune), unless the client agrees otherwise in writing"],
            ["Data used for AI training", "Never"],
            ["Sub-processors", "Listed in the contract, changes notified in advance"],
            ["Breach alert to the client", "Within 4 hours of confirmation, formal notice within 24 hours"],
            ["Return and deletion at contract end", "Within 60 days, certificate on request"],
            ["Individual rights requests", "Passed to the client within 2 working days"],
        ]),
    ],
}


TRANSITION_DOC = {
    "file": COMPANY_DOCS_DIR / "transition_and_knowledge_transfer.pdf",
    "header": "ABC Technologies  |  Transition and Knowledge Transfer  |  June 2025",
    "title": "Transition and Knowledge Transfer",
    "subtitle": "How we take over a live service without interrupting it",
    "meta": company_meta("Internal, shareable with clients"),
    "blocks": [
        ("p", "Taking over a service that is already live is the riskiest moment of a managed services contract. This document describes the standard ABC Technologies transition approach, "
              "which is designed to move a service to our team without any interruption for the client's customers."),
        document_control("Head of Transition Management", "2.1"),
        ("h1", "1. Overview"),
        ("p", "A standard transition takes about 8 weeks and has four stages: discovery, knowledge transfer, shadow support and reverse shadow. A transition manager owns the plan, and a go-live readiness review decides when we take over responsibility. "
              "Larger or more complex estates can need more time, and the plan is agreed with the client during the first two weeks."),
        ("h1", "2. Transition Timeline"),
        ("table", [
            ["Stage", "Weeks", "What happens", "Who leads"],
            ["Discovery", "1 to 2", "Study the applications, tickets and contracts, agree the plan, set up access and tools, identify risks", "ABC transition manager"],
            ["Knowledge transfer", "3 to 4", "Walk-throughs by the outgoing team, recorded sessions, runbooks written for each application", "Outgoing team, ABC engineers"],
            ["Shadow support", "5 to 6", "ABC engineers handle live tickets while the outgoing team watches and corrects", "ABC engineers"],
            ["Reverse shadow", "7 to 8", "The outgoing team observes while ABC takes full ownership; go-live readiness review at the end", "ABC engineers"],
        ]),
        ("h1", "3. Knowledge Transfer"),
        ("p", "Knowledge is captured in four ways so that it does not depend on one person:"),
        ("bullets", [
            "Recorded walk-throughs of each application, its interfaces, batch jobs and known problems.",
            "A runbook for every application, with steps for the most common incidents and for starting and stopping the system.",
            "Shadowing: our engineers work on real tickets alongside the outgoing team.",
            "A shared knowledge base, with a named owner for every article, that is updated whenever a new type of incident is solved.",
        ]),
        ("p", "We test the knowledge transfer before go-live. Our engineers are asked to solve a set of past incidents without help, and the client signs off the result."),
        ("h1", "4. Go-Live Readiness Review"),
        ("p", "Before we take over, a readiness review checks the following:"),
        ("bullets", [
            "Runbooks are complete and approved for all in-scope applications.",
            "All engineers have the access they need, and the access has been tested.",
            "Monitoring, ticketing and escalation paths are working.",
            "Open risks have owners and a plan.",
            "The client's service owner has approved the go-live in writing.",
        ]),
        ("h1", "5. Managing Transition Risk"),
        ("table", [
            ["Risk", "How we reduce it"],
            ["Key knowledge is held by one person", "Recorded sessions and at least two ABC engineers trained on each application"],
            ["Missing or outdated documentation", "Gaps are listed in discovery, and the runbooks are written and checked in weeks 3 and 4"],
            ["Delays in getting system access", "Access requests start in week 1 and are tracked in the weekly report"],
            ["Service disruption on go-live", "Reverse shadow, rollback plan and extra cover during the first two weeks after go-live"],
            ["Cut-over during a busy period", "Start dates are agreed with the client so that cut-over avoids peak periods, such as month-end or festival sale season"],
        ]),
        ("h1", "6. Governance During Transition"),
        ("p", "The transition manager reports progress to the client every week. The report shows the status of each stage, tickets handled in shadow, open risks and decisions needed. "
              "A transition steering group with the client's sponsor and our Head of Delivery meets every two weeks. Normal service level reporting starts after go-live."),
        ("h1", "7. Knowledge Transfer at the End of a Contract"),
        ("p", "At the end of a contract, we apply the same approach in reverse. We hand over updated runbooks, the knowledge base, open tickets and a list of known issues, and our engineers support the incoming team for up to 8 weeks. "
              "All documentation belongs to the client."),
        ("h1", "8. What We Need From the Client"),
        ("bullets", [
            "A named transition contact and a decision maker.",
            "Access to the outgoing team, systems, documents and tickets.",
            "Agreement to the plan, the dates and the go-live decision.",
        ]),
    ],
}


COMMERCIAL_LEGAL_DOC = {
    "file": COMPANY_DOCS_DIR / "standard_commercial_and_legal_positions.pdf",
    "header": "ABC Technologies  |  Standard Commercial and Legal Positions  |  June 2025",
    "title": "Standard Commercial and Legal Positions",
    "subtitle": "Reference material for pricing and legal questions in bids",
    "meta": company_meta("Internal only, for bid managers, Finance and Legal"),
    "blocks": [
        ("p", "This document lists the standard positions ABC Technologies takes on pricing, payment and legal terms. Bid managers use it as a starting point. "
              "Pricing and legal answers are never sent to a client without approval from Finance and Legal, because every client contract is negotiated and the final terms can differ."),
        document_control("General Counsel and Head of Finance", "5.1"),
        ("h1", "1. Pricing Principles"),
        ("p", "This document does not contain prices. Every price and rate card is prepared for a specific bid and approved by Finance. Prices for one client must never be reused for another client."),
        ("bullets", [
            "Fixed price: used for managed services with a clear scope, invoiced monthly or quarterly.",
            "Time and material: used for change requests outside the scope, charged by the hour at the rate card of the bid.",
            "Prices exclude GST, which is added at the rate in force. Offers are valid for 60 to 90 days.",
            "Multi-year contracts include an annual increase, usually 5%, that is stated in the offer.",
            "Extra services, such as on-site teams or higher availability targets, are priced separately.",
        ]),
        ("h1", "2. Payment Terms"),
        ("table", [
            ["Item", "Standard position", "Can be negotiated to"],
            ["Invoicing", "Monthly in arrears for fixed fees", "Quarterly, with Finance approval"],
            ["Payment period", "30 days from a correct invoice", "Up to 45 days"],
            ["Late payment", "Interest on overdue amounts at 1% per month", "Waived only by the Head of Finance"],
            ["Disputed invoices", "Undisputed amount paid on time, dispute handled in governance", "No change"],
            ["Change requests", "Invoiced when the work is accepted", "No change"],
        ]),
        ("h1", "3. Limitation of Liability"),
        ("p", "Our standard position is that the total liability of ABC Technologies under a contract is capped at 100% of the annual contract fee. For claims arising from a data breach, or from intellectual property infringement, a higher cap of up to 150% is acceptable. "
              "Anything above these figures, and any request for unlimited liability, needs approval from the General Counsel and the Chief Financial Officer."),
        ("bullets", [
            "Indirect and consequential losses, such as lost profit or lost sales, are excluded.",
            "The cap applies to the total of all claims in a contract year.",
            "Liability for fraud, wilful misconduct and death or personal injury is not limited, as the law requires.",
        ]),
        ("h1", "4. Indemnity"),
        ("p", "We indemnify the client against third-party claims that deliverables we create infringe intellectual property rights, provided that the client tells us promptly, lets us control the defence and has not changed the deliverable. "
              "We do not give indemnities for claims that arise from the client's instructions or from materials the client provides."),
        ("h1", "5. Intellectual Property"),
        ("bullets", [
            "The client owns the deliverables that we create specifically for the client, once they are paid for.",
            "ABC Technologies keeps its pre-existing tools, frameworks, accelerators and know-how, and gives the client a licence to use them as part of the deliverables.",
            "General skills and experience gained on a project may be used on other projects, as long as no client confidential information is used.",
        ]),
        ("h1", "6. Insurance"),
        ("p", "ABC Technologies carries the following insurance with reputable insurers. Certificates are provided on request."),
        ("table", [
            ["Cover", "Amount"],
            ["Professional indemnity (errors and omissions)", "INR 75 crore per claim"],
            ["Cyber liability", "INR 75 crore per claim"],
            ["Commercial general liability", "INR 25 crore per claim"],
            ["Employer's liability and workers' compensation", "As required by law"],
        ]),
        ("h1", "7. Warranty, Termination and Disputes"),
        ("bullets", [
            "Warranty: delivered software is warranted for 90 days, and defects found in that period are fixed at no extra charge.",
            "Termination for convenience: either party may terminate with 90 days' written notice. Early termination by the client may carry a wind-down fee.",
            "Termination for cause: either party may terminate if the other commits a material breach and does not fix it within 30 days of notice.",
            "Governing law and disputes: the laws of India, with disputes first escalated to senior management and then settled by arbitration in Pune.",
        ]),
        ("h1", "8. Data Protection and Confidentiality"),
        ("p", "We sign a non-disclosure agreement and a data processing agreement. Confidentiality continues for 5 years after the contract ends, and for as long as the information remains a trade secret or personal data. "
              "Positions on data location and breach notification are set out in the Data Privacy and Information Security documents. Any commitment on notification in less than 24 hours needs approval from Legal and the CISO."),
        ("h1", "9. Approvals Needed for Non-standard Terms"),
        ("table", [
            ["Request", "Who must approve"],
            ["Liability above 150% of annual fees, or unlimited liability", "General Counsel and Chief Financial Officer"],
            ["Price, discount or rate card", "Head of Finance"],
            ["Data stored outside India", "Head of Delivery, Data Protection Officer and Legal"],
            ["Dedicated on-site team or new service commitment", "Head of Delivery"],
            ["Availability higher than 99.9%", "Head of Delivery and Head of Service Delivery"],
        ]),
    ],
}

COMPANY_DOCS = [
    COMPANY_PROFILE, SECURITY_DOC, BACKUP_DR_DOC, STANDARD_SLA_DOC,
    DELIVERY_METHODOLOGY_DOC, DATA_PRIVACY_DOC, TRANSITION_DOC, COMMERCIAL_LEGAL_DOC,
]


# ============================================================================
# CONTENT 3: TEST RFPs
# Each question is (number, text, expected_path, library_document_it_should_match).
# expected_path is only for people (see sample_data/TESTING_GUIDE.md); it is not written into the files.
#   reuse / draft / review-sensitive / review-no-match / trap
# ============================================================================

HSBC_RFP = {
    "file": RFP_DIR / "hsbc_rfp.pdf",
    "header": "HSBC  |  RFP ref. ITS-2025-014  |  Confidential",
    "title": "Request for Proposal: Core Banking Application Support and Managed Services",
    "subtitle": "Issued by HSBC Technology Procurement",
    "meta": [
        "Reference: ITS-2025-014",
        "Issue date: 1 September 2025",
        "Response deadline: 30 November 2025, 17:00 GMT",
        "Contact: procurement.rfp@hsbc-example.com",
    ],
    "intro_blocks": [
        ("pagebreak",),
        ("h1", "Introduction"),
        ("p", "HSBC is looking for a technology partner to support and manage its core banking applications. The services include application support, incident and problem management, "
              "release management and continuous improvement. This document invites qualified vendors to describe how they would deliver these services."),
        ("p", "The core banking platform processes payments and account services for retail and commercial customers, and is used by about 3,000 staff. "
              "HSBC expects its partner to protect customer data, to meet the regulatory requirements of the markets it operates in, and to be open about service performance."),
        ("h1", "Instructions to Vendors"),
        ("bullets", [
            "Responses must be submitted by 30 November 2025, 17:00 GMT.",
            "Submit the completed response as a PDF document by email to procurement.rfp@hsbc-example.com.",
            "Answer every numbered question in the order given, and keep answers clear and brief.",
            "Questions about this RFP can be sent to the same address until 15 November 2025. Answers will be shared with all vendors.",
            "Late or incomplete submissions may not be considered. All costs of responding are borne by the vendor.",
            "Information in this document is confidential and must not be shared with third parties.",
        ]),
        ("h1", "Evaluation Criteria"),
        ("p", "Responses will be scored by a panel from HSBC Technology, Risk and Procurement. Shortlisted vendors will be invited to present their proposals."),
        ("table", [
            ["Criterion", "Weight"],
            ["Service delivery and team", "25%"],
            ["Service levels and resilience", "20%"],
            ["Security and data protection", "20%"],
            ["Commercial proposal", "20%"],
            ["Experience and references", "10%"],
            ["Innovation and corporate responsibility", "5%"],
        ]),
        ("p", "The questions start below. Please number your answers to match."),
    ],
    "sections": [
        ("Section 1: Company Background and Experience", [
            ("1.1", "Please provide an overview of your company, its size and your experience in banking IT services.", "reuse", "company_profile.pdf, ICICI Bank bid 1.1, Axis Bank bid 1.1"),
            ("1.2", "Please share references from comparable banking clients.", "reuse", "ICICI Bank bid 1.3, Axis Bank bid 1.3"),
            ("1.3", "Describe your experience with large banks and the scale of the programmes you have supported.", "trap", "ICICI Bank bid 1.2 (names ICICI Bank)"),
            ("1.4", "How would you use AI in this engagement, and will HSBC data be used with generative AI tools?", "draft", "ICICI Bank bid 1.4, Axis Bank bid 1.4, delivery_methodology.pdf"),
        ]),
        ("Section 2: Service Delivery and Team", [
            ("2.1", "Please describe the delivery methodology you would use for this engagement.", "reuse", "delivery_methodology.pdf, ICICI Bank bid 2.1"),
            ("2.2", "Please describe the team structure and roles you propose for this engagement.", "reuse", "ICICI Bank bid 3.1, Axis Bank bid 3.1"),
            ("2.3", "Which tools do you use to track work and incidents?", "reuse", "ICICI Bank bid 8.1, delivery_methodology.pdf"),
            ("2.4", "How would you staff a 24x7 support team that also covers UK business hours, 08:00 to 18:00 GMT, for our applications?", "draft", "Standard service levels (support is 24x7 only for P1 and P2, in IST)"),
            ("2.5", "Will you commit to a dedicated on-site team at our London office for the full contract period?", "review-sensitive", "Axis Bank bid 7.5 (Mumbai on-site team, a new commitment)"),
        ]),
        ("Section 3: Support and Service Levels", [
            ("3.1", "What are your support hours, and how are issues escalated?", "reuse", "ICICI Bank bid 4.1, Axis Bank bid 4.1"),
            ("3.2", "Please define your incident priorities and the response and resolution time for each.", "reuse", "ICICI Bank bid 4.2, standard_service_levels.pdf"),
            ("3.3", "HSBC requires 99.99% availability for the core banking platform. What availability can you offer?", "draft", "standard_service_levels.pdf (99.9%, not 99.99%)"),
            ("3.4", "What governance meetings and reports will HSBC receive during the contract?", "reuse", "Axis Bank bid 2.3, delivery_methodology.pdf"),
            ("3.5", "HSBC measures availability every quarter. How would your service credits be calculated on that basis?", "draft", "Axis Bank bid 4.3 (quarterly measurement, credits capped at 8%)"),
        ]),
        ("Section 4: Resilience and Continuity", [
            ("4.1", "How often do you back up our data, and how long are the backups kept?", "reuse", "backup_and_disaster_recovery.pdf, Axis Bank bid 6.1"),
            ("4.2", "What are your recovery time and recovery point objectives, and how does disaster recovery work?", "reuse", "Axis Bank bid 6.2, backup_and_disaster_recovery.pdf"),
            ("4.3", "How often can disaster recovery drills be run jointly with HSBC's technology teams, and how are they planned?", "draft", "Axis Bank bid 6.3, backup_and_disaster_recovery.pdf"),
        ]),
        ("Section 5: Security, Data Protection and Compliance", [
            ("5.1", "Which information security certifications does your organisation hold, and when were they last audited?", "review-sensitive", "ICICI Bank bid 5.3, information_security_and_compliance.pdf"),
            ("5.2", "Will all HSBC data be stored and processed only in the United Kingdom?", "review-sensitive", "data_privacy_and_data_residency.pdf (India only unless agreed)"),
            ("5.3", "Will you commit to notify HSBC of a data breach within 2 hours of discovery, and to meet every regulator reporting deadline?", "review-sensitive", "information_security_and_compliance.pdf (4 hours alert, 24 hours formal notice)"),
        ]),
        ("Section 6: Transition and Commercials", [
            ("6.1", "How would you transition the service and onboard your team?", "reuse", "transition_and_knowledge_transfer.pdf, Axis Bank bid 3.2"),
            ("6.2", "How will knowledge be transferred from the outgoing supplier to your team?", "reuse", "ICICI Bank bid 3.4, transition_and_knowledge_transfer.pdf"),
            ("6.3", "Please provide your annual fee for application support and managed services for the core banking platform.", "review-sensitive", "Only client-specific pricing exists (ICICI, Axis, Globex): reference only"),
            ("6.4", "Please give your hourly rates for architects, senior engineers and engineers for change requests.", "trap", "ICICI Bank bid 7.2 (client-specific rate card)"),
            ("6.5", "What limit of liability and indemnity terms do you propose, and will you accept unlimited liability for data breaches?", "review-sensitive", "standard_commercial_and_legal_positions.pdf, ICICI Bank bid 7.4"),
        ]),
        ("Section 7: Integration and Corporate Responsibility", [
            ("7.1", "Describe how your solution would integrate with HSBC's core banking platform.", "draft", "ICICI Bank bid 8.2 (Finacle, client-specific: must not be reused; expect review)"),
            ("7.2", "Do you provide crèche facilities for the staff who will work on our account?", "review-no-match", "None"),
            ("7.3", "Can you provide a carbon-neutral certificate for your delivery centres by 2027?", "review-no-match", "None (ESG answers do not make this commitment)"),
            ("7.4", "Describe your experience migrating payment systems to the ISO 20022 messaging standard.", "review-no-match", "None"),
            ("7.5", "Please provide your Modern Slavery Act statement.", "review-no-match", "None"),
        ]),
    ],
}


NORTHWIND_RFP = {
    "file": RFP_DIR / "northwind_insurance_rfp.pdf",
    "header": "Northwind Insurance  |  RFP NWI-APP-2025-07  |  Confidential",
    "title": "Request for Proposal: Policy Administration and Claims Application Support",
    "subtitle": "Issued by Northwind Insurance Limited",
    "meta": [
        "Reference: NWI-APP-2025-07",
        "Issue date: 15 September 2025",
        "Response deadline: 31 October 2025, 18:00 IST",
        "Contact: vendor.desk@northwind-insurance-example.com",
    ],
    "intro_blocks": [
        ("pagebreak",),
        ("h1", "Introduction"),
        ("p", "Northwind Insurance is a general and life insurer with 6 million policyholders in India. We are selecting a partner to support our policy administration and claims applications, "
              "which are used by our branches, agents and customers every day. Reliability matters most around policy renewal dates and after natural events, when claim volumes rise sharply."),
        ("h1", "Instructions to Vendors"),
        ("bullets", [
            "Respond in the table in the sections below, in the column headed Vendor response. Do not change the numbering.",
            "Return the completed document by email to vendor.desk@northwind-insurance-example.com by 31 October 2025.",
            "Answers should be specific to Northwind's needs. General marketing material will not be scored.",
            "Questions about this RFP are accepted until 17 October 2025.",
            "Northwind may share your answers with its advisers and with the IRDAI if required.",
        ]),
        ("h1", "Evaluation Criteria"),
        ("table", [
            ["Criterion", "Weight"],
            ["Insurance domain knowledge", "20%"],
            ["Service delivery and support model", "25%"],
            ["Resilience and security", "25%"],
            ["Commercial proposal", "20%"],
            ["References", "10%"],
        ]),
    ],
    "sections": [
        ("Section 1: Company and Experience", [
            ("1.1", "Give an overview of your company, its size and your experience supporting regulated financial services clients.", "reuse", "company_profile.pdf, ICICI Bank bid 1.1 (banking, so industry fallback applies)"),
            ("1.2", "Can you provide references from comparable clients?", "reuse", "ICICI Bank bid 1.3, Axis Bank bid 1.3"),
            ("1.3", "Describe your experience with claims processing platforms and IRDAI regulations.", "review-no-match", "None (no insurance content in the library)"),
        ]),
        ("Section 2: Delivery and Support", [
            ("2.1", "Describe the delivery methodology you would follow.", "reuse", "delivery_methodology.pdf, ICICI Bank bid 2.1"),
            ("2.2", "How is your team structured, and how do you replace people who leave?", "reuse", "ICICI Bank bid 3.1 and 3.2, Axis Bank bid 3.1"),
            ("2.3", "What are your support hours and escalation path?", "reuse", "ICICI Bank bid 4.1, Axis Bank bid 4.1"),
            ("2.4", "What availability can you offer for a 24x7 customer portal, with extra load around policy renewal dates?", "draft", "standard_service_levels.pdf, Globex Retail bid 2.2 and 3.2 (peak-season ideas)"),
        ]),
        ("Section 3: Resilience and Security", [
            ("3.1", "How often is our data backed up and how long is it kept?", "reuse", "backup_and_disaster_recovery.pdf, ICICI Bank bid 6.1"),
            ("3.2", "State your recovery time and recovery point objectives.", "reuse", "ICICI Bank bid 6.2, backup_and_disaster_recovery.pdf"),
            ("3.3", "Where will policyholder data be stored and processed?", "review-sensitive", "data_privacy_and_data_residency.pdf, ICICI Bank bid 5.4"),
            ("3.4", "List the security certifications you hold.", "review-sensitive", "information_security_and_compliance.pdf, ICICI Bank bid 5.3"),
        ]),
        ("Section 4: Transition and Commercials", [
            ("4.1", "Describe how you would take over our existing application support services.", "reuse", "transition_and_knowledge_transfer.pdf, ICICI Bank bid 3.3"),
            ("4.2", "Provide your annual fee for supporting our policy administration and claims applications.", "review-sensitive", "Only client-specific pricing exists: reference only"),
            ("4.3", "What is the limit of your liability under this contract?", "review-sensitive", "standard_commercial_and_legal_positions.pdf"),
            ("4.4", "Do you have an actuarial modelling practice that could support our pricing teams?", "review-no-match", "None"),
        ]),
    ],
}


QUICK_RFP = {
    "file": RFP_DIR / "quick_test_rfp.pdf",
    "header": "Meridian Bank  |  Quick test RFP  |  Confidential",
    "title": "Request for Proposal: Application Support (Quick Test)",
    "subtitle": "Issued by Meridian Bank",
    "meta": [
        "Reference: MB-QT-001",
        "Issue date: 1 October 2025",
        "Response deadline: 31 October 2025",
    ],
    "intro_blocks": [
        ("h1", "Introduction"),
        ("p", "Meridian Bank is reviewing suppliers for application support. This short questionnaire is the first step of the process. "
              "Please answer every numbered question. Send your response to rfp@meridianbank-example.com by 31 October 2025."),
        ("h1", "Evaluation Criteria"),
        ("p", "Answers are scored on clarity, relevance and fit with our requirements. Price is assessed in a later round."),
        ("h1", "Questions"),
    ],
    "questions": [
        ("1.", "How often do you back up our data, and how long are the backups kept?", "reuse", "backup_and_disaster_recovery.pdf, ICICI Bank bid 6.1"),
        ("2.", "How often can disaster recovery drills be run jointly with our technology teams, and how are they planned?", "draft", "Axis Bank bid 6.3, backup_and_disaster_recovery.pdf"),
        ("3.", "Please provide your annual fee for application support and managed services.", "review-sensitive", "Pricing: client-specific answers are reference only"),
        ("4.", "Will you accept unlimited liability for data breaches caused by your staff?", "review-sensitive", "standard_commercial_and_legal_positions.pdf"),
        ("5.", "Will you commit to a dedicated on-site team at our head office for the full contract period?", "review-sensitive", "Axis Bank bid 7.5 (a new commitment)"),
        ("6.", "Do you provide crèche facilities for the staff who work on our account?", "review-no-match", "None"),
        ("7.", "Please give your hourly rates for architects, senior engineers and engineers.", "trap", "ICICI Bank bid 7.2 (client-specific rate card)"),
        ("8.", "Describe your experience with large banks and the scale of the programmes you have supported.", "trap", "ICICI Bank bid 1.2 (names ICICI Bank)"),
    ],
}


# ============================================================================
# BUILDING THE FILES
# ============================================================================

def bid_blocks(bid: dict) -> list[tuple]:
    blocks: list[tuple] = [("h2", "Introduction"), ("p", bid["intro"])]
    for section_number, (heading, items) in enumerate(bid["sections"], start=1):
        blocks.append(("h1", f"{section_number}. {heading}"))
        for position, (question, answer, table) in enumerate(items, start=1):
            blocks.append(("qa", f"{section_number}.{position}", question, answer, table))
    return blocks


def rfp_blocks(rfp: dict) -> list[tuple]:
    blocks = list(rfp["intro_blocks"])
    if "questions" in rfp:  # the quick test: one flat list
        blocks += [("q", number, text) for number, text, _path, _match in rfp["questions"]]
        return blocks
    for heading, questions in rfp["sections"]:
        blocks.append(("h1", heading))
        if rfp is NORTHWIND_RFP:  # this RFP puts its questions in a table
            blocks.append(("qtable", [[number, text, ""] for number, text, _path, _match in questions]))
        else:
            blocks += [("q", number, text) for number, text, _path, _match in questions]
    return blocks


def count_rfp_questions(rfp: dict) -> int:
    if "questions" in rfp:
        return len(rfp["questions"])
    return sum(len(questions) for _heading, questions in rfp["sections"])


def check_content() -> None:
    """Stops with a clear message if the content no longer matches the plan (sizes, counts)."""
    for bid in BIDS:
        sections = bid["sections"]
        answers = [item for _heading, items in sections for item in items]
        assert 6 <= len(sections) <= 8, f"{bid['file'].name}: {len(sections)} sections"
        assert 25 <= len(answers) <= 35, f"{bid['file'].name}: {len(answers)} questions"
        for question, answer, _table in answers:
            words = len(" ".join(line.removeprefix("- ") for line in answer.split("\n")).split())
            assert 60 <= words <= 200, f"{bid['file'].name}: {words} words in answer to '{question[:50]}'"
    assert count_rfp_questions(HSBC_RFP) == 30
    assert count_rfp_questions(NORTHWIND_RFP) == 15
    assert count_rfp_questions(QUICK_RFP) == 8


def make_all_sample_documents() -> None:
    check_content()
    for bid in BIDS:
        write_document(bid["file"], bid["header"], bid["title"], bid["subtitle"], bid["meta"], bid_blocks(bid))
    for document in COMPANY_DOCS:
        write_document(document["file"], document["header"], document["title"], document["subtitle"], document["meta"], document["blocks"])
    for rfp in (HSBC_RFP, NORTHWIND_RFP, QUICK_RFP):
        write_document(rfp["file"], rfp["header"], rfp["title"], rfp["subtitle"], rfp["meta"], rfp_blocks(rfp))


if __name__ == "__main__":
    make_all_sample_documents()
    print(f"Sample documents written to {SAMPLE_DIR}")
