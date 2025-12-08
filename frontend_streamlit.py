import streamlit as st
import requests
import matplotlib.pyplot as plt
import pandas as pd

# UI styling
st.set_page_config(page_title="Policy Classifier", page_icon="🔐", layout="centered")
st.markdown(
    """
    <style>
        .main {background-color: #f6f8fa;}
        .stTextArea textarea {
            background-color: #eaf1fb; 
            font-size: 1.1em;
            color: #000000;
            border: 2px solid #0057b7;
            border-radius: 5px;
        }
        .stButton button {
            background-color: #0057b7; 
            color: white; 
            font-weight: bold;
            border-radius: 5px;
            border: none;
        }
        .stButton button:hover {
            background-color: #003d82;
        }
        .risk-high {color: #D7263D; font-weight: bold;}
        .risk-medium {color: #F6C85F; font-weight: bold;}
        .risk-low {color: #2ECC71; font-weight: bold;}
        .dataframe {
            border-collapse: collapse;
            width: 100%;
        }
        .dataframe td, .dataframe th {
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }
        .dataframe th {
            background-color: #0057b7;
            color: white;
            font-weight: bold;
        }
        .dataframe tr:nth-child(even) {
            background-color: #f9f9f9;
        }
    </style>
    """, unsafe_allow_html=True)

st.title("🔐 Privacy Policy Clause Classifier")
st.subheader("Analyze and classify ToS / Privacy Policy content using AI")

col1, col2 = st.columns([3, 1])
with col1:
    selected_model = st.selectbox(
        "Select Model:",
        options=["bert", "deberta", "deberta-v2"],
        format_func=lambda x: f"BERT (Uncased)" if x == "bert" else ("DeBERTa v3 (Base)" if x == "deberta" else "DeBERTa v3 (Base v2)"),
        help="Choose between BERT and DeBERTa models for classification"
    )
with col2:
    st.info(f"📊 Model: {selected_model.upper()}")

text_input = st.text_area(
    "Paste a section of Terms of Service or Privacy Policy here:",
    height=170,
    help="Works best on clear paragraphs or sections. Long documents will work, but may take longer to classify."
)

THRESHOLD_DISPLAY = 0.3  # Use a lower display threshold to match backend predictions
LABELS = [
    "First Party Collection/Use", "Third Party Sharing/Collection", "User Choice/Control", 
    "User Access, Edit & Deletion", "Data Retention", "Data Security", "Policy Change", 
    "Do Not Track", "International & Specific Audiences", "Miscellaneous and Other", "Contact Information", 
    "User Choices/Consent Mechanisms"
]

if st.button("🔎 Classify Section"):
    if len(text_input.strip()) < 12:
        st.warning("Please enter a substantial policy or ToS section.")
    else:
        try:
            # Change this URL if running FastAPI somewhere else
            response = requests.post(
                "http://localhost:8000/predict", json={"text": text_input, "model": selected_model}
            )
            result = response.json()
            st.markdown("### 🧾 Prediction Results")
            
            # Use backend predictions directly (risks are already aligned with labels)
            positive_labels = result.get("labels", [])
            risks = result.get("risks", [])
            
            # Get scores for positive labels
            if positive_labels:
                confidences = []
                label_to_score = {lbl: score for lbl, score in zip(LABELS, result["scores"])}
                for lbl in positive_labels:
                    confidences.append(label_to_score.get(lbl, 0))
                
                st.success("✅ **The following privacy categories were detected:**")
                
                # Create a better formatted dataframe
                df_results = pd.DataFrame({
                    "Category": positive_labels,
                    "Confidence": [f"{conf*100:.1f}%" for conf in confidences],
                    "Risk Level": [f"🔴 {r.upper()}" if r == "high" else (f"🟡 {r.upper()}" if r == "medium" else f"🟢 {r.upper()}") for r in risks]
                })
                
                # Display with custom formatting
                st.dataframe(df_results, width='stretch', hide_index=True)
            else:
                st.info("ℹ️ No categories detected above the threshold.")

            # Bar chart for all categories
            st.markdown("#### 📈 Category Confidence Overview")
            chart_data = {lbl: score for lbl, score in zip(LABELS, result["scores"])}
            st.bar_chart(chart_data)

            # PIE CHART RISK OVERVIEW AT THE BOTTOM
            if "risk_percentage" in result and positive_labels:
                st.markdown("#### 📊 Risk Level Summary")
                labels_chart = []
                sizes = []
                colors = ["#D7263D","#F6C85F","#2ECC71"]  # Red, yellow, green for high/medium/low
                for i, lvl in enumerate(["high","medium","low"]):
                    val = float(result["risk_percentage"].get(lvl, 0))
                    if val > 0:
                        labels_chart.append(lvl.capitalize())
                        sizes.append(val)
                if sizes:
                    fig, ax = plt.subplots(figsize=(8, 6))
                    wedges, texts, autotexts = ax.pie(
                        sizes, labels=labels_chart, colors=colors[:len(sizes)],
                        autopct='%1.1f%%', startangle=90, 
                        wedgeprops=dict(edgecolor='white', linewidth=2)
                    )
                    # Make percentage text bold and white
                    for autotext in autotexts:
                        autotext.set_color('white')
                        autotext.set_weight('bold')
                        autotext.set_fontsize(11)
                    ax.axis('equal')
                    st.pyplot(fig, width='stretch')
                    summary_txt = ", ".join(f"**{labels_chart[i]}**: {sizes[i]:.1f}%" for i in range(len(sizes)))
                    st.markdown(f"📌 Risk composition: {summary_txt}")
                else:
                    st.info("No risk levels detected for selected input.")

            st.divider()
            st.caption(f"✓ Model Used: **{result['model_used']}**")
        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot connect to backend. Make sure FastAPI server is running on http://localhost:8000")
        except KeyError as e:
            st.error(f"❌ Unexpected response format from backend: {str(e)}")
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

st.markdown("---")
st.caption("Powered by Streamlit & FastAPI • Hugging Face Transformers")
