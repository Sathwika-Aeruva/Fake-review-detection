import streamlit as st
import pickle
import re
import time
import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer
from scipy.sparse import hstack
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from db import init_db, register_user, login_user, save_result, get_user_results
from report import generate_pdf_report

# =========================
# INIT
# =========================
nltk.download('stopwords', quiet=True)
nltk.download('punkt', quiet=True)
init_db()

model = pickle.load(open("model.pkl", "rb"))
tfidf = pickle.load(open("vectorizer.pkl", "rb"))
scaler = pickle.load(open("scaler.pkl", "rb"))

ps = PorterStemmer()
stop_words = set(stopwords.words('english'))

# =========================
# TEXT CLEANING
# =========================
def clean_text(text):
    text = str(text).lower()
    text = re.sub('[^a-zA-Z]', ' ', text)
    words = text.split()
    words = [ps.stem(w) for w in words if w not in stop_words]
    return " ".join(words)

# =========================
# RULE-BASED LOGIC
# =========================
def rule_check(review, prediction):
    spam_words = ["buy now", "free", "click", "offer", "limited", "guarantee"]
    for word in spam_words:
        if word in review.lower():
            return "Fake"
    return prediction

# =========================
# PREDICTION FUNCTION
# =========================
def predict_review(review):
    cleaned = clean_text(review)
    text_vec = tfidf.transform([cleaned])
    extra = [[
        len(review),
        review.count('!'),
        sum(1 for w in review.split() if w.isupper())
    ]]
    final_input = hstack((text_vec, extra))
    final_input = scaler.transform(final_input)
    result = model.predict(final_input)[0]
    prediction = "Fake" if result == 1 else "Genuine"
    return rule_check(review, prediction)

# =========================
# EXTRACT PRODUCT ID
# =========================
def extract_product_id(url):
    match = re.search(r'/dp/([A-Z0-9]+)', url)
    if match:
        return match.group(1)
    return None

# =========================
# GET REVIEW PAGE URL
# =========================
def get_review_url(url):
    product_id = extract_product_id(url)
    if product_id:
        return f"https://www.amazon.in/product-reviews/{product_id}"
    return None

# =========================
# SCRAPE REVIEWS
# =========================
def get_reviews(url):
    try:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        driver.get(url)
        time.sleep(3)
        try:
            driver.find_element(By.PARTIAL_LINK_TEXT, "See all reviews").click()
            time.sleep(3)
        except:
            pass
        reviews = []
        review_elements = driver.find_elements(By.CSS_SELECTOR, '[data-hook="review-body"]')
        for r in review_elements:
            text = r.text.strip()
            if text:
                reviews.append(text)
        driver.quit()
        return reviews[:10]
    except Exception as e:
        return []

# =========================
# SESSION STATE DEFAULTS
# =========================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user_email" not in st.session_state:
    st.session_state.user_email = ""
if "page" not in st.session_state:
    st.session_state.page = "Login"
if "last_results" not in st.session_state:
    st.session_state.last_results = []
if "last_input" not in st.session_state:
    st.session_state.last_input = ""
if "last_input_type" not in st.session_state:
    st.session_state.last_input_type = ""

# =========================
# PAGE CONFIG
# =========================
st.set_page_config(page_title="Fake Review Detector", layout="wide")

# =========================
# SIDEBAR NAVIGATION
# =========================
with st.sidebar:
    st.title("🛒 Fake Review Detector")
    st.markdown("---")

    if st.session_state.logged_in:
        st.success(f"👤 {st.session_state.user_email}")
        st.markdown("---")
        if st.button("🔍 Analyze by URL", use_container_width=True):
            st.session_state.page = "Analyze URL"
        if st.button("📝 Analyze by Text", use_container_width=True):
            st.session_state.page = "Analyze Text"
        if st.button("📄 Report", use_container_width=True):
            st.session_state.page = "Report"
        st.markdown("---")
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.user_email = ""
            st.session_state.page = "Login"
            st.rerun()
    else:
        if st.button("🔐 Login", use_container_width=True):
            st.session_state.page = "Login"
        if st.button("📋 Register", use_container_width=True):
            st.session_state.page = "Register"

# =========================
# PAGE: LOGIN
# =========================
if st.session_state.page == "Login":
    st.title("🔐 Login")
    email = st.text_input("Email", key="login_email")
    password = st.text_input("Password", type="password", key="login_pass")
    if st.button("Login", type="primary"):
        if email.strip() == "" or password.strip() == "":
            st.warning("Please fill in all fields.")
        elif login_user(email.strip(), password):
            st.session_state.logged_in = True
            st.session_state.user_email = email.strip()
            st.session_state.page = "Analyze URL"
            st.success("Login successful!")
            st.rerun()
        else:
            st.error("Invalid email or password.")
    st.markdown("Don't have an account? Use **Register** in the sidebar.")

# =========================
# PAGE: REGISTER
# =========================
elif st.session_state.page == "Register":
    st.title("📋 Register")
    email = st.text_input("Email", key="reg_email")
    password = st.text_input("Password", type="password", key="reg_pass")
    confirm = st.text_input("Confirm Password", type="password", key="reg_confirm")
    if st.button("Register", type="primary"):
        if email.strip() == "" or password.strip() == "":
            st.warning("Please fill in all fields.")
        elif password != confirm:
            st.error("Passwords do not match.")
        else:
            success, msg = register_user(email.strip(), password)
            if success:
                st.success(msg + " Please login.")
                st.session_state.page = "Login"
                st.rerun()
            else:
                st.error(msg)

# =========================
# PROTECTED PAGES
# =========================
elif not st.session_state.logged_in:
    st.warning("⚠️ Please login to access this page.")
    st.session_state.page = "Login"
    st.rerun()

# =========================
# PAGE: ANALYZE BY URL
# =========================
elif st.session_state.page == "Analyze URL":
    st.title("🔍 Analyze Reviews by URL")
    url = st.text_input("Enter Amazon Product URL")

    if st.button("Analyze Reviews", type="primary"):
        if url.strip() == "":
            st.warning("Please enter a valid URL.")
        else:
            with st.spinner("Fetching and analyzing reviews..."):
                reviews = get_reviews(url)

            if not reviews:
                st.error("Could not fetch reviews. Check the URL or try again.")
            else:
                fake_count = 0
                total = len(reviews)
                results = []

                for review in reviews:
                    result = predict_review(review)
                    results.append((review, result))
                    save_result(st.session_state.user_email, review, result)
                    if result == "Fake":
                        fake_count += 1
                        st.markdown(
                            f"<div style='background:#ffd6d6;padding:10px;border-left:5px solid red;border-radius:5px;margin-bottom:8px'>"
                            f"<b>❌ Fake</b><br>{review}</div>",
                            unsafe_allow_html=True
                        )
                    else:
                        st.markdown(
                            f"<div style='background:#d6ffd6;padding:10px;border-left:5px solid green;border-radius:5px;margin-bottom:8px'>"
                            f"<b>✅ Genuine</b><br>{review}</div>",
                            unsafe_allow_html=True
                        )

                st.subheader("📊 Summary")
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Reviews", total)
                col2.metric("Fake", fake_count, delta=f"{fake_count/total*100:.1f}%", delta_color="inverse")
                col3.metric("Genuine", total - fake_count, delta=f"{(total-fake_count)/total*100:.1f}%")

                st.session_state.last_results = results
                st.session_state.last_input = url
                st.session_state.last_input_type = "URL"

# =========================
# PAGE: ANALYZE BY TEXT
# =========================
elif st.session_state.page == "Analyze Text":
    st.title("📝 Analyze a Single Review")
    review_text = st.text_area("Paste your review here", height=150)

    if st.button("Analyze Review", type="primary"):
        if review_text.strip() == "":
            st.warning("Please paste a review to analyze.")
        else:
            with st.spinner("Analyzing review..."):
                result = predict_review(review_text.strip())

            save_result(st.session_state.user_email, review_text.strip(), result)

            if result == "Fake":
                st.markdown(
                    "<div style='background:#ffd6d6;padding:15px;border-left:6px solid red;border-radius:6px;font-size:18px'>"
                    "❌ <b>Prediction: Fake Review</b></div>",
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    "<div style='background:#d6ffd6;padding:15px;border-left:6px solid green;border-radius:6px;font-size:18px'>"
                    "✅ <b>Prediction: Genuine Review</b></div>",
                    unsafe_allow_html=True
                )

            st.session_state.last_results = [(review_text.strip(), result)]
            st.session_state.last_input = review_text.strip()
            st.session_state.last_input_type = "Text"

# =========================
# PAGE: REPORT
# =========================
elif st.session_state.page == "Report":
    st.title("📄 Analysis Report")

    results = st.session_state.last_results
    if not results:
        st.info("No analysis done yet. Run an analysis first from 'Analyze URL' or 'Analyze Text'.")
    else:
        total = len(results)
        fake_count = sum(1 for _, p in results if p == "Fake")
        genuine_count = total - fake_count

        st.subheader("📊 Summary")
        col1, col2, col3 = st.columns(3)
        col1.metric("Total", total)
        col2.metric("Fake", fake_count)
        col3.metric("Genuine", genuine_count)

        st.subheader("📋 Results")
        for review, prediction in results:
            if prediction == "Fake":
                st.markdown(
                    f"<div style='background:#ffd6d6;padding:8px;border-left:4px solid red;border-radius:4px;margin-bottom:6px'>"
                    f"<b>❌ Fake</b> — {review[:120]}{'...' if len(review) > 120 else ''}</div>",
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"<div style='background:#d6ffd6;padding:8px;border-left:4px solid green;border-radius:4px;margin-bottom:6px'>"
                    f"<b>✅ Genuine</b> — {review[:120]}{'...' if len(review) > 120 else ''}</div>",
                    unsafe_allow_html=True
                )

        st.subheader("⬇️ Download PDF Report")
        if st.button("Generate PDF Report", type="primary"):
            with st.spinner("Generating PDF..."):
                pdf_bytes = generate_pdf_report(
                    st.session_state.user_email,
                    st.session_state.last_input_type,
                    st.session_state.last_input,
                    results
                )
            st.download_button(
                label="📥 Download Report",
                data=pdf_bytes,
                file_name="fake_review_report.pdf",
                mime="application/pdf"
            )

        st.markdown("---")
        st.subheader("🕓 Your Past Analyses")
        past = get_user_results(st.session_state.user_email)
        if past:
            for row in past[:20]:
                inp, pred, ts = row
                color = "#ffd6d6" if pred == "Fake" else "#d6ffd6"
                icon = "❌" if pred == "Fake" else "✅"
                st.markdown(
                    f"<div style='background:{color};padding:6px 10px;border-radius:4px;margin-bottom:4px;font-size:13px'>"
                    f"{icon} <b>{pred}</b> | {ts[:16]} | {inp[:80]}{'...' if len(inp) > 80 else ''}</div>",
                    unsafe_allow_html=True
                )
        else:
            st.info("No past results found.")
