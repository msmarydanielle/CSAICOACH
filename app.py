import streamlit as st
import json
import openai
from datetime import datetime

# --- CONFIGURATION & SETUP ---
st.set_page_config(page_title="AI Coaching Platform", layout="wide")
st.title("🧩 Universal AI Coaching Platform")

# Sidebar for API Key
api_key = st.sidebar.text_input("OpenAI API Key", type="password")
if api_key:
    openai.api_key = api_key

# Initialize Session State to store the Client Profile
if "client_profile" not in st.session_state:
    st.session_state.client_profile = {
        "company_name": "",
        "roles": [],
        "risk_keywords": [],
        "core_services": [],
        "upsell_triggers": [],
        "scoring_criteria": []
    }

# --- PROMPTS (The Brain) ---

# 1. The Extraction Prompt (Analyzes uploaded docs)
EXTRACTION_SYSTEM_PROMPT = """
You are a Business Analyst. Analyze the text provided by the user (SOPs, Playbooks).
Extract the following configuration variables for an AI Coaching Tool in JSON format:
- "company_name": String
- "roles": List of strings (e.g., CSM, AM)
- "risk_keywords": List of strings (Churn signals like 'Budget cuts')
- "core_services": List of strings (In-scope items)
- "upsell_triggers": List of strings (Out-of-scope requests)
- "scoring_criteria": List of strings (e.g., 'Root Cause Analysis')
- "escalation_rules": Dictionary (Key=Issue, Value=Owner)

If data is missing, make a best guess based on context.
"""

# 2. The Master Coaching Prompt (The dynamic template we built earlier)
def generate_coaching_prompt(profile, transcript, call_type):
    return f"""
    ### SYSTEM ROLE
    You are the {profile['company_name']} Meeting Coach.
    
    ### CONTEXT & ROLES
    Roles on call: {', '.join(profile['roles'])}.
    Meeting Type: {call_type}.
    
    ### SCORING CRITERIA (1-10)
    Grade based on: {', '.join(profile['scoring_criteria'])}.
    
    ### RISK DETECTION (RED FLAGS)
    Flag immediately if client mentions: {', '.join(profile['risk_keywords'])}.
    
    ### UPSELL DETECTION
    Flag if client asks for: {', '.join(profile['upsell_triggers'])}.
    
    ### OUTPUT FORMAT
    Provide a structured report:
    1. Scorecard (1-10)
    2. What Went Well (with timestamps)
    3. Opportunities (with timestamps)
    4. OPERATIONAL FLAGS (Churn Risks, New Upsells) - REQUIRED
    5. Draft Follow-up Email
    
    ### TRANSCRIPT
    {transcript}
    """

# --- UI LAYOUT ---

tab1, tab2, tab3 = st.tabs(["1. Build Client Profile", "2. View Logic", "3. Run Coaching"])

# === TAB 1: INGESTION & SETUP ===
with tab1:
    st.header("Step 1: Upload Knowledge Base")
    st.info("Upload Playbooks, Scoring Matrices (PDF/TXT), or Escalation CSVs here.")
    
    uploaded_files = st.file_uploader("Upload Company Docs", accept_multiple_files=True, type=['txt', 'csv', 'md'])
    
    if st.button("Analyze Documents & Auto-Build Profile"):
        if not api_key:
            st.error("Please enter API Key in sidebar.")
        elif not uploaded_files:
            st.warning("Please upload files first.")
        else:
            # Aggregate text from files
            raw_text = ""
            for uploaded_file in uploaded_files:
                raw_text += uploaded_file.read().decode("utf-8") + "\n\n"
            
            with st.spinner("Extracting logic from documents..."):
                try:
                    # Run the Extraction Agent
                    response = openai.chat.completions.create(
                        model="gpt-4o",
                        messages=[
                            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                            {"role": "user", "content": f"Here are the documents:\n{raw_text[:20000]}"} # Limit for demo
                        ],
                        response_format={"type": "json_object"}
                    )
                    extracted_data = json.loads(response.choices[0].message.content)
                    st.session_state.client_profile.update(extracted_data)
                    st.success("Profile Extracted! Review below.")
                except Exception as e:
                    st.error(f"Error extracting data: {e}")

    st.markdown("---")
    st.header("Step 2: Verify & Refine Profile")
    
    # Form to Edit/Verify the Extracted Data
    with st.expander("Edit Company Details", expanded=True):
        st.session_state.client_profile['company_name'] = st.text_input("Company Name", st.session_state.client_profile['company_name'])
        
        col1, col2 = st.columns(2)
        with col1:
            roles_txt = st.text_area("Roles (comma-separated)", ", ".join(st.session_state.client_profile['roles']))
            st.session_state.client_profile['roles'] = [x.strip() for x in roles_txt.split(",")]
            
            risks_txt = st.text_area("Churn Keywords (Red Flags)", ", ".join(st.session_state.client_profile['risk_keywords']))
            st.session_state.client_profile['risk_keywords'] = [x.strip() for x in risks_txt.split(",")]

        with col2:
            services_txt = st.text_area("Core Services", ", ".join(st.session_state.client_profile['core_services']))
            st.session_state.client_profile['core_services'] = [x.strip() for x in services_txt.split(",")]
            
            upsell_txt = st.text_area("Upsell Triggers (Out of Scope)", ", ".join(st.session_state.client_profile['upsell_triggers']))
            st.session_state.client_profile['upsell_triggers'] = [x.strip() for x in upsell_txt.split(",")]

# === TAB 2: VIEW LOGIC ===
with tab2:
    st.header("Current Configuration Profile")
    st.json(st.session_state.client_profile)
    st.caption("This JSON object is what makes the AI specific to this client.")

# === TAB 3: RUN COACHING ===
with tab3:
    st.header("Step 3: Analyze a Call")
    
    col_a, col_b = st.columns([1, 2])
    
    with col_a:
        call_type = st.selectbox("Call Type", ["Onboarding", "QBR", "Escalation", "Renewal", "Check-in"])
        transcript_input = st.text_area("Paste Call Transcript", height=400)
        run_btn = st.button("Generate Coaching Report", type="primary")
    
    with col_b:
        if run_btn and transcript_input:
            with st.spinner("Analyzing call against Client Profile..."):
                # Generate the Dynamic Prompt
                final_system_prompt = generate_coaching_prompt(
                    st.session_state.client_profile, 
                    transcript_input, 
                    call_type
                )
                
                # Call LLM
                try:
                    coach_res = openai.chat.completions.create(
                        model="gpt-4o",
                        messages=[
                            {"role": "system", "content": final_system_prompt},
                            {"role": "user", "content": "Here is the transcript. Grade it now."}
                        ]
                    )
                    report = coach_res.choices[0].message.content
                    
                    # Display Report
                    st.markdown("### 📝 Coaching Report")
                    st.markdown(report)
                    
                    # Download Button
                    st.download_button("Download Report", report, file_name=f"Coaching_Report_{datetime.now().strftime('%Y-%m-%d')}.txt")
                    
                except Exception as e:
                    st.error(f"Error running analysis: {e}")