
import streamlit as st
import pymupdf
import pytesseract
import hashlib
import pandas as pd
import re

from datetime import date
from decimal import Decimal, InvalidOperation
from PIL import Image
from io import BytesIO

from src.extractor import extract_invoice_fields
from src.validator import validate_invoice
from src.duplicate import detect_duplicate

from src.database import (
    initialize_database,
    save_invoice,
    get_all_invoices
)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Invoice Assistant | AP Workspace",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==================================================
# CUSTOM DESIGN SYSTEM
# ==================================================

st.markdown("""
<style>

/* Global */
.stApp {
    background-color: #F5F7FB;
    color: #172033;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

[data-testid="stHeader"] {
    background: transparent;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #111C32;
}

[data-testid="stSidebar"] * {
    color: #E8EDF7;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: #B7C4D9;
}

[data-testid="stSidebar"] hr {
    border-color: #34425A;
}

/* Headings */
h1, h2, h3 {
    color: #172033 !important;
    letter-spacing: -0.5px;
}

h1 {
    font-weight: 750 !important;
}

h2 {
    font-weight: 700 !important;
}

h3 {
    font-weight: 650 !important;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E5EAF2;
    padding: 18px 20px;
    border-radius: 14px;
    box-shadow: 0 2px 8px rgba(20, 35, 65, 0.035);
}

[data-testid="stMetricLabel"] {
    color: #68758A;
    font-size: 13px;
}

[data-testid="stMetricValue"] {
    color: #172033;
    font-weight: 750;
}

/* Containers */
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border-color: #E5EAF2 !important;
    border-radius: 14px;
}

/* Inputs */
.stTextInput input,
.stNumberInput input,
.stDateInput input,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 9px;
}

/* Buttons */
.stButton button {
    border-radius: 9px;
    font-weight: 600;
    min-height: 42px;
}

/* File uploader */
[data-testid="stFileUploader"] {
    background-color: #F8FAFF;
    border: 1px dashed #9DB5DE;
    border-radius: 12px;
    padding: 12px;
}

/* Dataframes */
[data-testid="stDataFrame"] {
    border: 1px solid #E5EAF2;
    border-radius: 10px;
}

/* Alerts */
[data-testid="stAlert"] {
    border-radius: 10px;
}

/* Custom hero */
.hero {
    background: linear-gradient(120deg, #152744 0%, #244D85 100%);
    padding: 30px 34px;
    border-radius: 18px;
    margin-bottom: 24px;
    color: white;
}

.hero h1 {
    color: white !important;
    font-size: 31px;
    margin: 0 0 8px 0;
}

.hero p {
    color: #D5E3F7;
    font-size: 14px;
    margin: 0;
}

.section-label {
    color: #64748B;
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-bottom: 5px;
}

.small-muted {
    color: #738198;
    font-size: 13px;
}

</style>
""", unsafe_allow_html=True)


# ==================================================
# DATABASE INITIALIZATION
# ==================================================

initialize_database()


# ==================================================
# SESSION STATE
# ==================================================

if "current_invoice" not in st.session_state:
    st.session_state.current_invoice = None

if "navigation" not in st.session_state:
    st.session_state.navigation = "Dashboard"


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def go_to_process_invoice():
    """
    Streamlit executes this callback before rerunning
    the script and recreating the navigation radio.
    """
    st.session_state.navigation = "Process Invoice"


def normalize_text(value):

    if not value:
        return ""

    return "".join(
        character.lower()
        for character in str(value)
        if character.isalnum()
    )


def normalize_amount(value):

    if value is None:
        return None

    try:

        cleaned = re.sub(
            r"[^\d.\-]",
            "",
            str(value).replace(",", "")
        )

        return Decimal(cleaned)

    except (InvalidOperation, ValueError):
        return None


def find_previously_paid_invoice(invoice, previous_invoices):

    vendor = normalize_text(invoice.get("vendor"))

    invoice_number = normalize_text(
        invoice.get("invoice_number")
    )

    amount = normalize_amount(
        invoice.get("total")
    )

    paid_invoices = [
        record
        for record in previous_invoices
        if record.get("payment_status") == "Paid"
    ]

    for record in paid_invoices:

        previous_vendor = normalize_text(
            record.get("vendor")
        )

        previous_number = normalize_text(
            record.get("invoice_number")
        )

        if (
            vendor
            and invoice_number
            and vendor == previous_vendor
            and invoice_number == previous_number
        ):
            return record, "Same vendor and invoice number"

    for record in paid_invoices:

        previous_vendor = normalize_text(
            record.get("vendor")
        )

        previous_amount = normalize_amount(
            record.get("total")
        )

        if (
            vendor
            and amount is not None
            and vendor == previous_vendor
            and amount == previous_amount
        ):
            return record, "Same vendor and invoice amount"

    return None, None


def convert_to_date(value):

    if not value:
        return None

    if isinstance(value, date):
        return value

    try:
        return date.fromisoformat(str(value))

    except ValueError:
        return None


def extract_from_pdf(file_bytes):

    document = pymupdf.open(
        stream=file_bytes,
        filetype="pdf"
    )

    extracted_text = []

    for page in document:

        text = page.get_text().strip()

        if len(text) < 20:

            pix = page.get_pixmap(dpi=200)

            image = Image.open(
                BytesIO(pix.tobytes("png"))
            )

            text = pytesseract.image_to_string(image)

        extracted_text.append(text)

    document.close()

    return "\n\n".join(extracted_text)


def extract_from_image(file_bytes):

    image = Image.open(
        BytesIO(file_bytes)
    )

    return pytesseract.image_to_string(image)


def get_status_label(status):

    if status == "Ready for clerk approval":
        return "🟢 Ready for approval"

    if status == "Human review required":
        return "🟠 Needs review"

    return status


# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    st.markdown("""
    <div style="padding: 12px 0 20px 0;">
        <div style="font-size: 28px;">📄</div>
        <div style="font-size: 21px; font-weight: 750; color: white;">
            Invoice Assistant
        </div>
        <div style="font-size: 12px; color: #A9BAD3;">
            Accounts Payable Workspace
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown("### WORKSPACE")

    page = st.radio(
        "Navigation",
        ["Dashboard", "Process Invoice", "Invoice History"],
        key="navigation",
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown("### ABOUT")

    st.caption(
        "Automated invoice extraction, "
        "validation and duplicate detection."
    )

    st.caption(
        "Designed for human-reviewed "
        "accounts payable workflows."
    )

    st.divider()

    st.markdown("**Payment safety**")

    st.caption(
        "This application does not authorise "
        "or initiate payments."
    )

    st.markdown(
        "<div style='font-size:11px;color:#8495AF;"
        "padding-top:20px;'>INVOICE ASSISTANT · VERSION 1.0</div>",
        unsafe_allow_html=True
    )


# ==================================================
# LOAD DATABASE HISTORY
# ==================================================

try:
    invoice_history = get_all_invoices()

except Exception as error:
    invoice_history = []
    st.error(f"Unable to load invoice history: {error}")


total_invoices = len(invoice_history)

ready_invoices = sum(
    1 for record in invoice_history
    if record.get("verification_status") == "Ready for clerk approval"
)

review_invoices = sum(
    1 for record in invoice_history
    if record.get("verification_status") == "Human review required"
)

paid_invoices = sum(
    1 for record in invoice_history
    if record.get("payment_status") == "Paid"
)



# ==================================================
# DASHBOARD PAGE
# ==================================================

if page == "Dashboard":

    # 1. Main dashboard title — preserve existing hero design
    st.markdown("""
    <div class="hero">
        <div class="section-label" style="color:#AFC8EC;">
            ACCOUNTS PAYABLE WORKSPACE
        </div>
        <h1>Invoice Assistant</h1>
        <p>
            Process invoices, review extracted information
            and identify potential payment risks.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # 2. Process a new invoice — primary dashboard action
    with st.container(border=True):

        st.markdown("### 🚀 Process a new invoice")

        st.markdown(
            '<p class="small-muted">'
            'Upload an invoice to extract its details, '
            'check calculations and detect potential duplicates.'
            '</p>',
            unsafe_allow_html=True
        )

        st.button(
            "Process a new invoice →",
            type="primary",
            use_container_width=True,
            on_click=go_to_process_invoice
        )

    st.write("")

    # 3. Overview — invoice metrics
    st.markdown("### Overview")

    metric1, metric2, metric3, metric4 = st.columns(4)

    metric1.metric(
        "Total processed",
        total_invoices
    )

    metric2.metric(
        "Ready for approval",
        ready_invoices
    )

    metric3.metric(
        "Needs review",
        review_invoices
    )

    metric4.metric(
        "Marked as paid",
        paid_invoices
    )

    st.write("")

    # 4. Recent activity
    st.markdown("### Recent activity")

    if invoice_history:

        recent = invoice_history[:5]

        recent_df = pd.DataFrame([
            {
                "Vendor": record.get("vendor"),
                "Invoice Number": record.get("invoice_number"),
                "Total": record.get("total"),
                "Status": get_status_label(
                    record.get("verification_status")
                ),
                "Payment": record.get("payment_status", "Unpaid")
            }
            for record in recent
        ])

        st.dataframe(
            recent_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No invoices processed yet. "
            "Start by uploading your first invoice."
        )

# ==================================================
# PROCESS INVOICE PAGE
# ==================================================

elif page == "Process Invoice":

    st.markdown("""
    <div class="hero">
        <div class="section-label" style="color:#AFC8EC;">
            DOCUMENT PROCESSING
        </div>
        <h1>Process an invoice</h1>
        <p>
            Upload a PDF or image, review extracted information
            and verify the invoice before saving.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 01 · Upload document")

    with st.container(border=True):

        st.markdown("**Select an invoice document**")

        uploaded_file = st.file_uploader(
            "Drag and drop your invoice here or browse files",
            type=["pdf", "png", "jpg", "jpeg"],
            help="Supported formats: PDF, PNG and JPG."
        )

    if uploaded_file is not None:

        file_bytes = uploaded_file.getvalue()

        file_hash = hashlib.sha256(
            file_bytes
        ).hexdigest()

        current = st.session_state.current_invoice

        if current is None or current["file_hash"] != file_hash:

            try:

                with st.spinner("Extracting invoice information..."):

                    if uploaded_file.type == "application/pdf":

                        extracted_text = extract_from_pdf(
                            file_bytes
                        )

                    else:

                        extracted_text = extract_from_image(
                            file_bytes
                        )

                    if not extracted_text.strip():

                        st.warning(
                            "No readable text was detected. "
                            "Please check the document quality."
                        )

                        st.stop()

                    invoice_data = extract_invoice_fields(
                        extracted_text
                    )

                    st.session_state.current_invoice = {
                        "file_hash": file_hash,
                        "filename": uploaded_file.name,
                        "extracted_text": extracted_text,
                        "invoice_data": invoice_data
                    }

            except Exception as error:

                st.error(
                    f"Unable to process invoice: {error}"
                )

                st.stop()

        current = st.session_state.current_invoice
        invoice_data = current["invoice_data"]

        with st.expander("View original extracted text"):

            st.text_area(
                "Extracted document content",
                value=current["extracted_text"],
                height=220,
                disabled=True
            )

        st.markdown("### 02 · Review invoice details")

        st.caption(
            "Check the extracted information carefully. "
            "You can correct any field before verification."
        )

        with st.container(border=True):

            st.markdown("#### Invoice information")

            field_labels = {
                "vendor": "Vendor",
                "invoice_number": "Invoice Number",
                "invoice_date": "Invoice Date",
                "due_date": "Due Date",
                "subtotal": "Subtotal",
                "tax": "Tax",
                "total": "Total"
            }

            edited_invoice = {}

            field_names = list(field_labels.keys())

            col1, col2 = st.columns(2)

            for index, field in enumerate(field_names):

                column = col1 if index % 2 == 0 else col2

                with column:

                    edited_invoice[field] = st.text_input(
                        field_labels[field],
                        value=str(invoice_data.get(field) or ""),
                        key=f"edit_{field}_{file_hash}"
                    )

            # Keep extracted discount and shipping values
            # available for financial validation.
            # Keep all financial fields and their extraction status.
            edited_invoice["discount"] = invoice_data.get("discount")
            edited_invoice["shipping"] = invoice_data.get("shipping")

            financial_field_status = dict(
                invoice_data.get("financial_field_status", {})
            )

            # If the clerk corrects a financial field, treat the
            # corrected value as present. A blank correction needs review.
            for field in ["subtotal", "tax", "total"]:
                original_value = str(invoice_data.get(field) or "").strip()
                edited_value = str(edited_invoice.get(field) or "").strip()

                if edited_value != original_value:
                    financial_field_status[field] = (
                        "present" if edited_value else "uncertain"
                    )

            edited_invoice["financial_field_status"] = financial_field_status
                        
            # Preserve normalisation information from extraction.
            normalization_status = dict(
                invoice_data.get("normalization_status", {})
            )

            # A manually changed date should not retain the
            # original extraction ambiguity flag.
            for date_field in ["invoice_date", "due_date"]:

                original_value = str(
                    invoice_data.get(date_field) or ""
                ).strip()

                edited_value = str(
                    edited_invoice.get(date_field) or ""
                ).strip()

                if edited_value and edited_value != original_value:
                    normalization_status[date_field] = "manually_corrected"

            edited_invoice["normalization_status"] = normalization_status

            st.divider()

            st.markdown("#### Line items")

            st.caption(
                "Modify descriptions, quantities and prices "
                "or add and remove rows."
            )

            line_item_columns = [
                "description",
                "quantity",
                "unit_price",
                "line_total"
            ]

            original_items = pd.DataFrame(
                invoice_data.get("line_items", []),
                columns=line_item_columns
            )

            edited_items_df = st.data_editor(
                original_items,
                use_container_width=True,
                hide_index=True,
                num_rows="dynamic",
                key=f"edit_line_items_{file_hash}",
                column_config={
                    "description": st.column_config.TextColumn(
                        "Description"
                    ),
                    "quantity": st.column_config.NumberColumn(
                        "Quantity",
                        min_value=0,
                        step=1
                    ),
                    "unit_price": st.column_config.NumberColumn(
                        "Unit Price",
                        min_value=0.0,
                        format="%.2f"
                    ),
                    "line_total": st.column_config.NumberColumn(
                        "Line Total",
                        min_value=0.0,
                        format="%.2f"
                    )
                }
            )

            edited_invoice["line_items"] = (
                edited_items_df.to_dict(orient="records")
            )

        # ==========================================
        # PREVIOUS INVOICES
        # ==========================================

        all_invoices = get_all_invoices()

        previous_invoices = [
            record
            for record in all_invoices
            if record.get("file_hash") != file_hash
        ]

        existing_record = next(
            (
                record
                for record in all_invoices
                if record.get("file_hash") == file_hash
            ),
            None
        )

        # ==========================================
        # DUPLICATE DETECTION
        # ==========================================

        st.markdown("### 03 · Duplicate detection")

        duplicate_result = detect_duplicate(
            edited_invoice,
            previous_invoices,
            file_hash=file_hash
        )

        with st.container(border=True):

            if duplicate_result["is_duplicate"]:

                st.warning(
                    "⚠️ " + duplicate_result["message"]
                )

            else:

                st.success(
                    "✓ " + duplicate_result["message"]
                )

        # ==========================================
        # PAYMENT STATUS
        # ==========================================

        st.markdown("### 04 · Payment tracking")

        with st.container(border=True):

            st.caption(
                "Manually record payment status. "
                "No payments are initiated or authorised."
            )

            default_payment_status = (
                existing_record.get("payment_status", "Unpaid")
                if existing_record
                else "Unpaid"
            )

            payment_status_key = f"payment_status_{file_hash}"

            if payment_status_key not in st.session_state:

                st.session_state[payment_status_key] = (
                    default_payment_status
                )

            payment_status = st.selectbox(
                "Payment status",
                options=["Unpaid", "Paid"],
                key=payment_status_key
            )

            payment_date = None

            if payment_status == "Paid":

                existing_payment_date = (
                    convert_to_date(
                        existing_record.get("payment_date")
                    )
                    if existing_record
                    else None
                )

                if not existing_payment_date:
                    existing_payment_date = date.today()

                payment_date = st.date_input(
                    "Payment date",
                    value=existing_payment_date,
                    key=f"payment_date_{file_hash}"
                )

                st.success(
                    f"Marked as paid on "
                    f"{payment_date.strftime('%d %b %Y')}."
                )

            else:

                st.info(
                    "This invoice is currently marked as unpaid."
                )

        # ==========================================
        # PAID DUPLICATE WARNING
        # ==========================================

        paid_match, paid_match_reason = (
            find_previously_paid_invoice(
                edited_invoice,
                previous_invoices
            )
        )

        if paid_match:

            with st.container(border=True):

                st.error(
                    "Potential duplicate payment detected"
                )

                st.write(
                    f"Matching invoice: "
                    f"**{paid_match.get('invoice_number')}**"
                )

                st.write(
                    f"Vendor: {paid_match.get('vendor')}"
                )

                st.write(
                    f"Total: {paid_match.get('total')}"
                )

                st.write(
                    f"Payment date: {paid_match.get('payment_date')}"
                )

                st.caption(
                    f"Match reason: {paid_match_reason}. "
                    "Verify the original payment before proceeding."
                )

        # ==========================================
        # VALIDATION
        # ==========================================

        st.markdown("### 05 · Invoice verification")

        validation = validate_invoice(
            edited_invoice
        )

        if duplicate_result["is_duplicate"] or paid_match:

            final_status = "Human review required"

        else:

            final_status = validation["status"]

        with st.container(border=True):

            if final_status == "Ready for clerk approval":

                st.success(
                    "🟢 " + final_status
                )

            else:

                st.warning(
                    "🟠 " + final_status
                )

            st.divider()

            check_columns = st.columns(
                len(validation["checks"])
            )

            for index, (check_name, check_status) in enumerate(
                validation["checks"]
            ):

                with check_columns[index]:

                    if check_status == "Passed":
                        st.success(
                            f"✓ {check_name}"
                        )

                    elif check_status == "Failed":
                        st.error(
                            f"✕ {check_name}"
                        )

                    else:
                        st.warning(
                            f"Review: {check_name}"
                        )

            if validation["issues"]:

                st.divider()

                st.markdown("#### Issues requiring attention")

                for issue in validation["issues"]:
                    st.warning(issue)

            else:

                st.info(
                    "No validation issues were detected "
                    "by the current checks."
                )

        # ==========================================
        # SAVE INVOICE
        # ==========================================

        record = edited_invoice.copy()

        record["file_hash"] = file_hash
        record["filename"] = uploaded_file.name
        record["verification_status"] = final_status
        record["payment_status"] = payment_status
        record["payment_date"] = payment_date

        # Preserve original extraction and normalisation data.
        record["original_fields"] = invoice_data.get(
            "original_fields", {}
        )

        record["normalization_status"] = normalization_status
        record["financial_field_status"] = financial_field_status

        record["discount"] = edited_invoice.get("discount")
        record["shipping"] = edited_invoice.get("shipping")
        if st.button(
            "Save invoice record",
            type="primary",
            use_container_width=True
        ):

            try:

                save_invoice(record)

                st.success(
                    "Invoice record saved successfully!"
                )

                st.toast("Invoice saved to the database.", icon="✅")

            except Exception as error:

                st.error(
                    f"Unable to save invoice: {error}"
                )


# ==================================================
# INVOICE HISTORY PAGE
# ==================================================

elif page == "Invoice History":

    st.markdown("""
    <div class="hero">
        <div class="section-label" style="color:#AFC8EC;">
            RECORD MANAGEMENT
        </div>
        <h1>Invoice history</h1>
        <p>
            Search and review previously processed invoices,
            their verification results and payment records.
        </p>
    </div>
    """, unsafe_allow_html=True)

    if invoice_history:

        history_df = pd.DataFrame([
            {
                "Vendor": record.get("vendor") or "",
                "Invoice Number": record.get("invoice_number") or "",
                "Invoice Date": record.get("invoice_date") or "",
                "Due Date": record.get("due_date") or "",
                "Total": record.get("total") or "",
                "Verification Status": record.get(
                    "verification_status"
                ) or "",
                "Payment Status": record.get(
                    "payment_status", "Unpaid"
                ),
                "Payment Date": record.get("payment_date") or ""
            }
            for record in invoice_history
        ])

        with st.container(border=True):

            st.markdown("### Search and filter")

            search_column, status_column, payment_column = (
                st.columns([2, 1, 1])
            )

            with search_column:

                search_term = st.text_input(
                    "Search invoices",
                    placeholder="Search vendor or invoice number..."
                )

            with status_column:

                verification_filter = st.selectbox(
                    "Verification",
                    [
                        "All",
                        "Ready for clerk approval",
                        "Human review required"
                    ]
                )

            with payment_column:

                payment_filter = st.selectbox(
                    "Payment",
                    [
                        "All",
                        "Paid",
                        "Unpaid"
                    ]
                )

        filtered_df = history_df.copy()

        if search_term:

            mask = (
                filtered_df["Vendor"].str.contains(
                    search_term,
                    case=False,
                    na=False
                )
                |
                filtered_df["Invoice Number"].str.contains(
                    search_term,
                    case=False,
                    na=False
                )
            )

            filtered_df = filtered_df[mask]

        if verification_filter != "All":

            filtered_df = filtered_df[
                filtered_df["Verification Status"]
                == verification_filter
            ]

        if payment_filter != "All":

            filtered_df = filtered_df[
                filtered_df["Payment Status"]
                == payment_filter
            ]

        st.markdown("### Processed invoices")

        st.caption(
            f"Showing {len(filtered_df)} of {len(history_df)} records"
        )

        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No invoice records are available yet."
        )

    st.markdown("### Database summary")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total records",
        total_invoices
    )

    col2.metric(
        "Ready for approval",
        ready_invoices
    )

    col3.metric(
        "Needs review",
        review_invoices
    )


# ==================================================
# FOOTER
# ==================================================

st.markdown("""
<div style="
    border-top: 1px solid #E2E8F0;
    margin-top: 45px;
    padding-top: 18px;
    text-align: center;
    color: #7B8798;
    font-size: 12px;
">
    <strong>Invoice Assistant</strong>
    · Automated extraction with human verification
    <br>
    This application does not authorise or initiate payments.
</div>
""", unsafe_allow_html=True)
