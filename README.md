# Invoice Assistant: Pavan Joshi

A Streamlit-based invoice processing assistant designed to help accounts payable teams extract, review, validate, and track invoice information.

**Live Application:** [Invoice Assistant](https://pavan-1905-invoice-assistant-app-mrtdvs.streamlit.app)

**GitHub Repository:** [Invoice-Assistant](https://github.com/pavan-1905/Invoice-Assistant)

## The problem

Accounts payable teams receive invoices in different formats, including digitally generated PDFs and scanned documents. Manually entering invoice details, checking calculations, and identifying duplicate invoices can be time-consuming and error-prone.

I built Invoice Assistant to simplify this process by extracting invoice information, validating important fields, identifying possible duplicates, and highlighting invoices that require human attention.

The application supports human verification and correction. It does not initiate, authorise, or execute payments.

## Questions I asked (and the answers), and questions I'd still ask

### Questions considered during development

- Should scanned invoices be supported? Yes. OCR is used when ordinary PDF text extraction is unavailable.
- Should extracted information be editable? Yes. Clerks can correct invoice details and line items.
- Should the application automatically approve or pay invoices? No. It only assists with extraction and validation.
- What happens when information is missing or uncertain? The invoice is flagged for human review.
- How should duplicate invoices be identified? By comparing vendor and invoice information, amounts, and uploaded-file fingerprints.

### Questions I'd still ask

- Which invoice formats, languages, and currencies must be supported in production?
- What tolerance should be allowed for rounding differences?
- Which ERP or accounting system should the application integrate with?
- What access controls, audit requirements, and document-retention policies are needed?

## Assumptions I made

- Invoices are uploaded by authorised accounts payable clerks.
- Invoices may be digitally generated PDFs or scanned images.
- Extracted information is a suggestion and must be verified by a human.
- Missing, ambiguous, or inconsistent information should be flagged for review.
- Financial validation considers subtotal, discount, tax, and shipping.
- Duplicate detection uses invoice details, vendor information, amounts, and file fingerprints.
- Payment status is updated manually.
- SQLite is sufficient for this prototype.
- Sample invoices used for testing contain fictional information.

## What I built and how to run it

### Features

- Upload PDF, PNG, and JPG invoices.
- Extract text from digitally generated PDFs using PyMuPDF.
- Use Tesseract OCR for scanned PDFs and image files.
- Extract vendor name, invoice number, invoice date, due date, line items, subtotal, tax, discount, shipping, and total.
- Normalise dates and monetary values where possible.
- Validate required fields, date consistency, and financial calculations.
- Identify potential duplicates using invoice details and file fingerprints.
- Allow users to edit extracted invoice details and line items.
- Save invoice records in an SQLite database.
- View saved invoices through invoice history.
- Track payment status manually.
- Flag missing, uncertain, or inconsistent information for human review.

### Technology used

- Python
- Streamlit
- PyMuPDF
- Tesseract OCR and pytesseract
- SQLite
- Pandas
- Pillow
- Pytest

### Project structure

```text
Invoice-Assistant/
├── app.py
├── requirements.txt
├── packages.txt
├── pytest.ini
├── README.md
├── .gitignore
├── src/
│   ├── extractor.py
│   ├── validator.py
│   ├── duplicate.py
│   ├── database.py
│   └── normalizer.py
└── tests/
    ├── test_database.py
    ├── test_extractor.py
    ├── test_validator.py
    ├── test_duplicate.py
    └── test_normalizer.py
```

### Prerequisites

- Python 3.10 or later
- Tesseract OCR installed on the system

On macOS, install Tesseract using:

```bash
brew install tesseract
```

### Setup and installation

Clone the repository:

```bash
git clone https://github.com/pavan-1905/Invoice-Assistant.git
cd Invoice-Assistant
```

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python -m streamlit run app.py
```

The application will open in your browser.

### Run automated tests

```bash
python -m pytest -v
```

### Live deployment

The application is deployed using Streamlit Community Cloud.

[Open Invoice Assistant](https://pavan-1905-invoice-assistant-app-mrtdvs.streamlit.app)

## How I checked it works

I verified the application using automated tests and five sample invoices.

**Automated testing:**
- 22 automated tests passed.
- Tests cover extraction, validation, duplicate detection, normalisation, and database operations.

**Manual testing:**
- Five sample invoices were uploaded and tested.
- Standard invoice extraction was checked.
- Multiple line-item extraction was checked.
- Scanned-style invoice OCR was tested.
- An incomplete invoice with a missing due date was correctly flagged for human review.
- An invoice with an incorrect total was correctly flagged for human review.

PDF and PNG uploads were also checked on the deployed application.

## How I used AI tools

I used ChatGPT as a development assistant to help plan the application structure, understand implementation approaches, debug errors, improve invoice extraction and validation logic, and develop test cases.

I reviewed and integrated the suggested changes, ran the application locally, and verified the implementation through automated tests and manual invoice testing. AI supported the development process, while I was responsible for implementation, testing, and reviewing the final application.

## What I'd do next with more time

- Improve extraction accuracy for complex invoice layouts and tables.
- Support additional languages, currencies, and date formats.
- Add confidence scores for extracted fields.
- Improve duplicate detection with configurable matching thresholds.
- Add authentication, role-based access, and audit logs.
- Improve document storage and retention controls.
- Integrate with accounting and ERP systems.
- Expand testing with more real-world invoice variations.

## Demo: Live application and video

**Live application:** [Invoice Assistant](https://pavan-1905-invoice-assistant-app-mrtdvs.streamlit.app)

**Demo video:** [https://drive.google.com/file/d/1rLGug-eIp20-j9pkh-q6IT7fhKyFjf5_/view?usp=sharing]
