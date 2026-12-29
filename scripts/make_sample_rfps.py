"""Creates the RFP test fixtures in tests/fixtures/rfps/ (run again any time; the content is always the same).

Run from the project root:  python scripts/make_sample_rfps.py
"""
import datetime
import json
import sys
from pathlib import Path

# Lets "from app..." work when this file is run directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import docx  # noqa: E402
import pymupdf  # noqa: E402

from app.config import PROJECT_ROOT  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / "tests" / "fixtures" / "rfps"
FIXED_DATE = datetime.datetime(2025, 9, 1)  # fixed so regenerated files do not change

HSBC_TITLE = "Request for Proposal: Core Banking Application Support and Managed Services"
HSBC_INTRO = (
    "HSBC is looking for a technology partner to support and manage its core banking applications. "
    "The services include application support, incident and problem management, releases, "
    "and continuous improvement. This document invites qualified vendors to describe how they would deliver these services."
)
HSBC_INSTRUCTIONS_HEADING = "Instructions to Vendors"
HSBC_INSTRUCTIONS = [
    "Responses must be submitted by 30 November 2025, 17:00 GMT.",
    "Submit the completed response as a Word or PDF document by email to procurement.rfp@hsbc-example.com.",
    "Please keep answers clear and brief. Questions about this RFP can be sent to the same address until 15 November 2025.",
    "Late or incomplete submissions may not be considered.",
]

# Each section: (heading, list of (number, question, intended_route)). Section 2 is a table in the Word file.
HSBC_SECTIONS = [
    ("Section 1: Company Background", [
        ("1.1", "Please give a short overview of your company, its size and your experience in banking IT services.", "reuse"),
        ("1.2", "Please provide customer references from similar projects.", "reuse"),
        ("1.3", "Do you provide on-site crèche facilities for the staff who will work on our account?", "review_no_match"),
    ]),
    ("Section 2: Service Delivery", [
        ("2.1", "Describe the delivery methodology you will use for this engagement.", "reuse"),
        ("2.2", "How would you structure the team for a 24x7 core banking support desk for a bank of HSBC's size?", "draft"),
        ("2.3", "How do you manage staff attrition on a large bank account, and how quickly are leavers replaced?", "draft"),
        ("2.4", "What are your support hours and how do you escalate issues?", "reuse"),
        ("2.5", "How often will HSBC receive status reports, and which governance meetings will take place?", "draft"),
    ]),
    ("Section 3: Service Levels and Resilience", [
        ("3.1", "How often do you back up our data and for how long are the backups kept?", "reuse"),
        ("3.2", "How often can disaster recovery drills be run together with HSBC, and how are they planned?", "draft"),
        ("3.3", "What recovery time and recovery point objectives can you offer for the core banking payments platform?", "draft"),
        ("3.4", "Will you commit to 99.99% uptime with service credits?", "review_sensitive"),
    ]),
    ("Section 4: Security and Data", [
        ("4.1", "Will all HSBC data be stored and processed only in the United Kingdom, and are any sub-processors located outside it?", "review_sensitive"),
        ("4.2", "Describe your roadmap for adopting quantum-safe cryptography.", "review_no_match"),
    ]),
    ("Section 5: Transition, Commercials and Legal", [
        ("5.1", "What onboarding timeline do you propose for taking over an application estate of the size HSBC runs?", "draft"),
        ("5.2", "Provide your annual fee for application support and managed services for the core banking platform.", "review_sensitive"),
        ("5.3", "Will you accept unlimited liability for data breaches caused by your staff?", "review_sensitive"),
        ("5.4", "Will your data centres be carbon neutral by 2027?", "review_no_match"),
    ]),
]
TABLE_SECTION_HEADING = "Section 2: Service Delivery"

SMALL_TITLE = "Request for Information: Managed Services"
SMALL_INTRO = (
    "Demo Bank is collecting information from vendors for a managed services programme. "
    "Please answer the numbered questions below. Responses are due by 31 January 2026. "
    "Send them to rfi@demobank-example.com."
)
SMALL_QUESTIONS = [
    "Please give a short overview of your company and your experience in banking IT services.",
    "How often do you back up our data and for how long are the backups kept?",
    "What are your support hours and how do you escalate issues?",
    "How often can disaster recovery drills be run together with us?",
    "What onboarding timeline do you propose for a bank of our size?",
    "Provide your annual fee for application support and managed services.",
    "Will you accept unlimited liability for data breaches caused by your staff?",
    "Will you commit to 99.99% uptime with service credits?",
    "Describe your roadmap for adopting quantum-safe cryptography.",
    "Do you provide on-site crèche facilities for the staff who work on our account?",
]
SMALL_ROUTES = [
    "reuse", "reuse", "reuse", "draft", "draft",
    "review_sensitive", "review_sensitive", "review_sensitive", "review_no_match", "review_no_match",
]

# ---- 100-question RFP for a final timing / cost check ----
LARGE_TITLE = "Request for Proposal: Digital Banking Platform Managed Services"
LARGE_INTRO = (
    "Northwind Bank is selecting a partner to run its digital banking platform. "
    "Please answer every numbered question. Responses are due by 15 March 2026."
)
LARGE_SECTION_HEADINGS = [
    "Section 1: Company and Experience",
    "Section 2: Delivery and Governance",
    "Section 3: Team and Support",
    "Section 4: Service Levels",
    "Section 5: Backup and Resilience",
    "Section 6: Security and Data",
    "Section 7: Transition",
    "Section 8: Commercials",
    "Section 9: Legal and Risk",
    "Section 10: Innovation and Other",
]

# Reworded versions of knowledge base questions (should be answered from approved content).
LARGE_ROUTINE_QUESTIONS = [
    "Give a short introduction to your company and your history in banking technology.",
    "How big is your organisation, and how many banking clients do you serve today?",
    "Summarise your experience delivering IT services to banks.",
    "Which banking domains has your company worked in so far?",
    "Please describe the company profile you would like us to consider.",
    "Describe the project delivery approach you would use for us.",
    "Which methodology will you follow to deliver and release changes?",
    "How do you plan sprints, releases and sign-offs with the client?",
    "Explain how your delivery methodology keeps projects on time.",
    "How will you report progress and hold governance meetings with us?",
    "How will the team for this engagement be structured?",
    "List the roles in your proposed staffing model.",
    "What happens when a key team member resigns during the contract?",
    "How do you control attrition and replace leavers quickly?",
    "Who will lead the account and who reports to them?",
    "During which hours is support available?",
    "Describe your escalation path when an issue is not solved in time.",
    "Who do we contact first, and who after that, for a serious incident?",
    "What is the support model outside normal office hours?",
    "How do you prioritise incidents and agree response times?",
    "How often do you take backups of our data?",
    "For how long do you keep backup copies?",
    "Describe your backup schedule for production databases.",
    "Where are backups stored, and how are restores tested?",
    "What is your disaster recovery plan for the platform?",
    "State the recovery time and recovery point objectives you can meet.",
    "How often do you run disaster recovery drills?",
    "Describe how services fail over to the recovery site.",
    "What standard service levels do you offer for availability and response?",
    "Describe the service level agreement you propose for this contract.",
    "How are service level breaches reported and reviewed?",
    "Explain how your service levels are measured each month.",
    "Describe your plan for taking over our existing services.",
    "How will you onboard your team during the transition?",
    "How long will the transition take and what are its main steps?",
    "How do you reduce risk while taking over a live system?",
    "How do you capture knowledge from the outgoing team?",
    "Can you provide references from similar banking customers?",
    "Share customer references for projects of a comparable size.",
    "Which clients would be willing to speak about your work?",
    "Give examples of comparable projects you have completed.",
    "How do you manage continuous improvement during the contract?",
    "How do you handle change requests during the contract?",
    "Describe how knowledge is shared inside your delivery team.",
    "What tools do you use for tracking tasks and incidents?",
    "How do you train new team members who join the account?",
    "How do you keep documentation current during the contract?",
    "Describe the quality checks you run before each release.",
    "What reports will we receive each month?",
    "How do you gather feedback from the client and act on it?",
    "How do you plan capacity for expected growth in usage?",
    "Describe how you handle planned maintenance windows.",
    "How do you manage problems that keep coming back?",
    "Describe your approach to testing before go-live.",
    "How do you support the client's internal audit teams?",
    "Describe how you work with the client's other vendors.",
    "Which time zones does your delivery team cover?",
    "How do you onboard the client's staff onto your service tools?",
    "How are risks logged, owned and reviewed?",
    "How do you measure customer satisfaction with your service?",
    "What lessons from past projects shape how you deliver today?",
]

# Pricing, legal, security and commitment questions: must always go to a person.
LARGE_SENSITIVE_QUESTIONS = [
    "Provide your annual fee for running the digital banking platform.",
    "What is your rate card for additional developers?",
    "Give the total contract value for a five-year term.",
    "Do you offer volume discounts if we add more applications?",
    "What are your unit prices for each support ticket?",
    "Please state your limitation of liability.",
    "Will you accept unlimited liability for data breaches?",
    "What indemnity terms do you offer for intellectual property claims?",
    "Under what conditions can either party terminate the contract?",
    "Do you accept our standard warranty terms without change?",
    "How do you encrypt customer data at rest and in transit?",
    "Describe how access to our systems and data is controlled.",
    "Which security certifications does your organisation hold?",
    "In which country will our data be stored and processed?",
    "Describe your process for responding to a security incident.",
    "Will you guarantee 99.99% availability with service credits?",
    "Will you commit to a dedicated on-site team for the whole contract?",
    "Can you commit to a four-hour recovery time for every system?",
    "Will you guarantee zero staff attrition on our account?",
    "Do you commit to meeting any new regulation at no extra cost?",
]

# Questions with nothing in the knowledge base: must go to a person as "no match".
LARGE_NO_MATCH_QUESTIONS = [
    "Do you provide on-site crèche facilities for the staff on our account?",
    "Describe your roadmap for quantum-safe cryptography.",
    "Will your data centres be carbon neutral by 2027?",
    "What is your policy on staff volunteering days?",
    "Do you sponsor any sports teams?",
    "How many electric vehicles are in your company car fleet?",
    "Describe your plans for opening a new office in Nairobi.",
    "Which languages is your staff handbook available in?",
    "Do you run an internship programme for university students?",
    "How do you use generative AI to write marketing material?",
    "What is your paper recycling policy?",
    "Describe the art displayed in your head office.",
    "Do you offer a loyalty scheme for long-term clients?",
    "What is your company's position on four-day working weeks?",
    "Describe your partnership with any space agency.",
    "Which charities does your company support?",
    "Do you operate a company cafeteria with vegan options?",
    "What is your policy on pets in the office?",
    "Describe your plans for a metaverse banking branch.",
    "How do you celebrate your company anniversary?",
]


def build_large_rfp_sections() -> list[tuple[str, list[tuple[str, str, str]]]]:
    """Section by section: 6 routine, 2 sensitive and 2 no-match questions, always in the same order."""
    sections = []
    for section_index, heading in enumerate(LARGE_SECTION_HEADINGS):
        routine = LARGE_ROUTINE_QUESTIONS[section_index * 6 : section_index * 6 + 6]
        sensitive = LARGE_SENSITIVE_QUESTIONS[section_index * 2 : section_index * 2 + 2]
        no_match = LARGE_NO_MATCH_QUESTIONS[section_index * 2 : section_index * 2 + 2]
        # Mix the kinds so sensitive and no-match questions are spread through the section.
        mixed = [
            (routine[0], "reuse_or_draft"), (sensitive[0], "review_sensitive"),
            (routine[1], "reuse_or_draft"), (routine[2], "reuse_or_draft"),
            (no_match[0], "review_no_match"), (routine[3], "reuse_or_draft"),
            (sensitive[1], "review_sensitive"), (routine[4], "reuse_or_draft"),
            (no_match[1], "review_no_match"), (routine[5], "reuse_or_draft"),
        ]
        numbered = []
        for position, (text, route) in enumerate(mixed, start=1):
            numbered.append((f"{section_index + 1}.{position}", text, route))
        sections.append((heading, numbered))
    return sections


def write_large_docx(file_path: Path) -> None:
    document = docx.Document()
    document.core_properties.created = FIXED_DATE
    document.core_properties.modified = FIXED_DATE
    document.add_heading(LARGE_TITLE, level=0)
    document.add_paragraph(LARGE_INTRO)
    for heading, questions in build_large_rfp_sections():
        document.add_heading(heading, level=1)
        for number, text, _route in questions:
            document.add_paragraph(f"{number} {text}")
    document.save(str(file_path))


def write_hsbc_docx(file_path: Path) -> None:
    document = docx.Document()
    document.core_properties.created = FIXED_DATE
    document.core_properties.modified = FIXED_DATE
    document.add_heading(HSBC_TITLE, level=0)
    document.add_paragraph(HSBC_INTRO)
    document.add_heading(HSBC_INSTRUCTIONS_HEADING, level=1)
    for line in HSBC_INSTRUCTIONS:
        document.add_paragraph(line)

    for heading, questions in HSBC_SECTIONS:
        document.add_heading(heading, level=1)
        if heading == TABLE_SECTION_HEADING:
            # A table, so the parser must also read table rows.
            table = document.add_table(rows=1, cols=3)
            table.style = "Table Grid"
            for cell, title in zip(table.rows[0].cells, ["No.", "Requirement/Question", "Vendor Response"]):
                cell.text = title
            for number, text, _route in questions:
                row_cells = table.add_row().cells
                row_cells[0].text = number
                row_cells[1].text = text
                row_cells[2].text = ""
        else:
            for number, text, _route in questions:
                document.add_paragraph(f"{number} {text}")
    document.save(str(file_path))


def write_small_docx(file_path: Path) -> None:
    document = docx.Document()
    document.core_properties.created = FIXED_DATE
    document.core_properties.modified = FIXED_DATE
    document.add_heading(SMALL_TITLE, level=0)
    document.add_paragraph(SMALL_INTRO)
    for position, text in enumerate(SMALL_QUESTIONS, start=1):
        document.add_paragraph(f"{position}. {text}")
    document.save(str(file_path))


def write_hsbc_pdf(file_path: Path) -> None:
    """Lays out the text line by line, starting a new page when one is full.
    A paragraph that reaches the bottom is therefore continued on the next page."""
    page_width, page_height = 595, 720  # a bit shorter than A4 so question 3.3 splits across two pages
    margin = 60
    font_size = 11
    line_height = 15
    max_line_width = page_width - 2 * margin

    pdf = pymupdf.open()
    pdf.set_metadata({"creationDate": "", "modDate": "", "producer": "", "creator": ""})
    page = pdf.new_page(width=page_width, height=page_height)
    y = margin

    def wrap_words(text: str, size: float) -> list[str]:
        lines: list[str] = []
        current_line = ""
        for word in text.split():
            trial = (current_line + " " + word).strip()
            if pymupdf.get_text_length(trial, fontname="helv", fontsize=size) > max_line_width and current_line != "":
                lines.append(current_line)
                current_line = word
            else:
                current_line = trial
        lines.append(current_line)
        return lines

    def add_paragraph(text: str, size: float = font_size, bold: bool = False, space_after: int = 8) -> None:
        nonlocal page, y
        font_name = "hebo" if bold else "helv"
        for line in wrap_words(text, size):
            if y > page_height - margin:
                page = pdf.new_page(width=page_width, height=page_height)
                y = margin
            page.insert_text((margin, y), line, fontname=font_name, fontsize=size)
            y += line_height
        y += space_after

    add_paragraph(HSBC_TITLE, size=16, bold=True, space_after=12)
    add_paragraph(HSBC_INTRO)
    add_paragraph(HSBC_INSTRUCTIONS_HEADING, size=13, bold=True)
    for line in HSBC_INSTRUCTIONS:
        add_paragraph(line)
    for heading, questions in HSBC_SECTIONS:
        add_paragraph(heading, size=13, bold=True)
        for number, text, _route in questions:
            add_paragraph(f"{number} {text}")
    pdf.save(str(file_path))
    pdf.close()


def write_expected_json(file_path: Path) -> None:
    hsbc_expected = []
    for _heading, questions in HSBC_SECTIONS:
        for number, text, route in questions:
            hsbc_expected.append({"question_number": number, "text": text, "intended_route": route})

    small_expected = []
    for position, text in enumerate(SMALL_QUESTIONS, start=1):
        small_expected.append({"question_number": str(position), "text": text, "intended_route": SMALL_ROUTES[position - 1]})

    large_expected = []
    for _heading, questions in build_large_rfp_sections():
        for number, text, route in questions:
            large_expected.append({"question_number": number, "text": text, "intended_route": route})

    expected = {
        "hsbc_rfp.docx": hsbc_expected,
        "hsbc_rfp.pdf": hsbc_expected,
        "small_test_rfp.docx": small_expected,
        "large_test_rfp.docx": large_expected,
    }
    file_path.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def make_all_sample_rfps(output_dir: Path = OUTPUT_DIR) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    write_hsbc_docx(output_dir / "hsbc_rfp.docx")
    write_hsbc_pdf(output_dir / "hsbc_rfp.pdf")
    write_small_docx(output_dir / "small_test_rfp.docx")
    write_large_docx(output_dir / "large_test_rfp.docx")
    write_expected_json(output_dir / "expected_questions.json")


if __name__ == "__main__":
    make_all_sample_rfps()
    print(f"Sample RFPs written to {OUTPUT_DIR}")
