from fpdf import FPDF
from datetime import datetime
import unicodedata


def sanitize(text):
    """
    Convert text to latin-1 safe string.
    Replaces special Unicode chars (em-dash, smart quotes, etc.)
    with ASCII equivalents, then drops anything still non-latin-1.
    """
    replacements = {
        "\u2014": "-",   # em dash —
        "\u2013": "-",   # en dash –
        "\u2018": "'",   # left single quote '
        "\u2019": "'",   # right single quote '
        "\u201c": '"',   # left double quote "
        "\u201d": '"',   # right double quote "
        "\u2026": "...", # ellipsis …
        "\u00a0": " ",   # non-breaking space
        "\u2022": "*",   # bullet •
        "\u00ae": "(R)", # ®
        "\u00a9": "(C)", # ©
        "\u2122": "(TM)",# ™
    }
    for char, replacement in replacements.items():
        text = text.replace(char, replacement)

    # Normalize and encode to latin-1, drop anything still unrepresentable
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("latin-1", errors="ignore").decode("latin-1")
    return text


class ReviewReport(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.set_fill_color(30, 30, 60)
        self.set_text_color(255, 255, 255)
        self.cell(0, 12, "Fake Review Detection - Analysis Report", new_x="LMARGIN", new_y="NEXT", align="C", fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, sanitize(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Page {self.page_no()}"), align="C")


def generate_pdf_report(user_email, input_type, input_value, reviews_results):
    """
    reviews_results: list of (review_text, prediction) tuples
    """
    pdf = ReviewReport()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # --- Meta info ---
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(240, 240, 250)
    pdf.cell(0, 9, "Report Details", new_x="LMARGIN", new_y="NEXT", fill=True)
    pdf.set_font("Helvetica", "", 10)

    pdf.cell(40, 8, "User:", border=0)
    pdf.cell(0, 8, sanitize(user_email), new_x="LMARGIN", new_y="NEXT")

    pdf.cell(40, 8, "Input Type:", border=0)
    pdf.cell(0, 8, sanitize(input_type), new_x="LMARGIN", new_y="NEXT")

    pdf.cell(40, 8, "Input:", border=0)
    short_input = input_value if len(input_value) < 80 else input_value[:77] + "..."
    pdf.multi_cell(0, 8, sanitize(short_input))
    pdf.ln(4)

    # --- Summary ---
    total = len(reviews_results)
    fake_count = sum(1 for _, p in reviews_results if p == "Fake")
    genuine_count = total - fake_count
    fake_pct = (fake_count / total * 100) if total > 0 else 0
    genuine_pct = 100 - fake_pct

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(240, 240, 250)
    pdf.cell(0, 9, "Summary", new_x="LMARGIN", new_y="NEXT", fill=True)
    pdf.set_font("Helvetica", "", 10)

    pdf.cell(0, 8, f"Total Reviews Analyzed: {total}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(180, 0, 0)
    pdf.cell(0, 8, f"Fake Reviews: {fake_count} ({fake_pct:.1f}%)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 140, 0)
    pdf.cell(0, 8, f"Genuine Reviews: {genuine_count} ({genuine_pct:.1f}%)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    # --- Individual Results ---
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(240, 240, 250)
    pdf.cell(0, 9, "Individual Review Results", new_x="LMARGIN", new_y="NEXT", fill=True)

    for i, (review_text, prediction) in enumerate(reviews_results, 1):
        if prediction == "Fake":
            pdf.set_fill_color(255, 220, 220)
        else:
            pdf.set_fill_color(220, 255, 220)

        pdf.set_font("Helvetica", "B", 9)
        label = sanitize(f"Review #{i} - [{prediction}]")
        pdf.cell(0, 7, label, new_x="LMARGIN", new_y="NEXT", fill=True)

        pdf.set_font("Helvetica", "", 9)
        display_text = review_text if len(review_text) < 300 else review_text[:297] + "..."
        pdf.multi_cell(0, 6, sanitize(display_text))
        pdf.ln(2)

    return bytes(pdf.output())