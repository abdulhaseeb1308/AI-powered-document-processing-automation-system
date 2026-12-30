import streamlit as st
import os
import io
import fitz  # PyMuPDF
from PIL import Image
import numpy as np

# Import custom modules
from mock_generator import generate_mock_poa
from models import run_easyocr, run_signature_detection, run_grounding_dino
from extractor import extract_master_entities, map_signatures_to_names
from visualizer import draw_annotations, crop_bbox

# Set up Streamlit Page Configuration
st.set_page_config(
    page_title="AI Power of Attorney Analyzer",
    page_icon="📜",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject custom modern styling
st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
        
        /* Apply fonts */
        html, body, [class*="css"], .stMarkdown {
            font-family: 'Outfit', sans-serif !important;
        }
        
        /* Main header customization */
        .main-header {
            font-size: 38px;
            font-weight: 700;
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 5px;
        }
        
        .sub-header {
            font-size: 16px;
            color: #64748b;
            margin-bottom: 25px;
        }
        
        /* Custom card elements */
        .entity-card {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.03), 0 2px 4px -2px rgb(0 0 0 / 0.03);
            margin-bottom: 20px;
            color: #1e293b;
        }
        
        /* Styling badges */
        .badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 9999px;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-right: 6px;
            margin-bottom: 6px;
        }
        
        .badge-grantor {
            background-color: #fee2e2;
            color: #991b1b;
            border: 1px solid #fecaca;
        }
        
        .badge-grantee {
            background-color: #dcfce7;
            color: #166534;
            border: 1px solid #bbf7d0;
        }
        
        .badge-company {
            background-color: #dbeafe;
            color: #1e40af;
            border: 1px solid #bfdbfe;
        }
        
        .section-title {
            font-size: 15px;
            font-weight: 600;
            color: #0f172a;
            border-bottom: 2px solid #f1f5f9;
            padding-bottom: 6px;
            margin-bottom: 12px;
        }
        
        /* Border adjustments */
        .crop-container {
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            background-color: #f8fafc;
            padding: 10px;
            text-align: center;
            margin-bottom: 15px;
        }
    </style>
""", unsafe_allow_html=True)

# Initialize Session State Variables
if 'processed_data' not in st.session_state:
    st.session_state.processed_data = None
if 'master_entities' not in st.session_state:
    st.session_state.master_entities = None
if 'pdf_pages' not in st.session_state:
    st.session_state.pdf_pages = []
if 'pdf_name' not in st.session_state:
    st.session_state.pdf_name = None
if 'pdf_bytes' not in st.session_state:
    st.session_state.pdf_bytes = None

# Sidebar Content
st.sidebar.markdown("### ⚙️ Analysis Parameters")

# Model Thresholds
st.sidebar.markdown("**Grounding DINO (Logo/Stamp)**")
dino_box_thresh = st.sidebar.slider("DINO Bounding Box Threshold", 0.10, 0.90, 0.35, 0.05,
                                    help="Minimum confidence score to detect logo and stamps.")
dino_text_thresh = st.sidebar.slider("DINO Text Association Threshold", 0.10, 0.90, 0.25, 0.05,
                                     help="Confidence threshold for matching labels to text tokens.")

st.sidebar.markdown("**YOLOS (Handwritten Signatures)**")
yolos_thresh = st.sidebar.slider("YOLOS Signature Confidence Threshold", 0.10, 0.90, 0.30, 0.05,
                                 help="Minimum confidence score to detect handwritten signatures.")

st.sidebar.markdown("---")
st.sidebar.markdown("### 📜 System Information")
st.sidebar.markdown("""
- **Backend**: PyTorch (CPU Mode)
- **Signature Model**: YOLOS Signature Detection
- **Logo/Stamp Model**: Grounding DINO Tiny
- **OCR Engine**: EasyOCR
""")

# App Titles
st.markdown("<div class='main-header'>Power of Attorney Document Analysis</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-header'>AI-powered page-by-page detection and mapping of signatures, company stamps/seals, logos, and printed names.</div>", unsafe_allow_html=True)

# Upload/Select Document Block
st.markdown("### 📤 Step 1: Upload or Generate a Power of Attorney PDF")

col1, col2 = st.columns([3, 2])

with col1:
    uploaded_file = st.file_uploader("Upload Power of Attorney PDF", type=["pdf"])
    if uploaded_file is not None:
        file_bytes = uploaded_file.read()
        if st.session_state.pdf_name != uploaded_file.name:
            st.session_state.pdf_bytes = file_bytes
            st.session_state.pdf_name = uploaded_file.name
            st.session_state.processed_data = None
            st.session_state.master_entities = None
            st.session_state.pdf_pages = []
    else:
        # Clear uploaded file state if they click the remove button
        if st.session_state.pdf_name and st.session_state.pdf_name != "mock_power_of_attorney.pdf":
            st.session_state.pdf_bytes = None
            st.session_state.pdf_name = None
            st.session_state.processed_data = None
            st.session_state.master_entities = None
            st.session_state.pdf_pages = []

with col2:
    st.markdown("<div style='height: 25px;'></div>", unsafe_allow_html=True)
    if st.button("🚀 Generate & Load Sample POA Document", use_container_width=True):
        sample_path = "mock_power_of_attorney.pdf"
        generate_mock_poa(sample_path)
        with open(sample_path, "rb") as f:
            st.session_state.pdf_bytes = f.read()
            st.session_state.pdf_name = "mock_power_of_attorney.pdf"
            st.session_state.processed_data = None
            st.session_state.master_entities = None
            st.session_state.pdf_pages = []

if st.session_state.pdf_bytes is not None:
    # Load PDF and convert pages to PIL Images if not already done
    if not st.session_state.pdf_pages:
        with st.spinner("Converting PDF pages to images..."):
            doc = fitz.open(stream=st.session_state.pdf_bytes, filetype="pdf")
            pages = []
            for page in doc:
                # Render page at 150 DPI for high quality OCR and detection
                pix = page.get_pixmap(dpi=150)
                img_data = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_data))
                pages.append(img)
            st.session_state.pdf_pages = pages
            
    st.success(f"Loaded {len(st.session_state.pdf_pages)} page(s) from document: **{st.session_state.pdf_name}**")
            
    # Process Button
    if st.session_state.processed_data is None:
        st.info("⚠️ Note: The first run downloads ~600MB of model weights from Hugging Face. This may take 1-3 minutes depending on your internet connection. Subsequent page runs will be instant.")
        
        if st.button("🔍 Process and Extract Document Entities", type="primary", use_container_width=True):
            processed_pages = {}
            all_ocr_texts = []
            
            # Progress tracking
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            total_pages = len(st.session_state.pdf_pages)
            
            for page_idx, page_img in enumerate(st.session_state.pdf_pages):
                page_num = page_idx + 1
                status_text.markdown(f"**Processing Page {page_num}/{total_pages}...**")
                
                # Progress steps inside a page
                p_base = page_idx / total_pages
                
                # 1. OCR
                status_text.markdown(f"Processing Page {page_num}/{total_pages} - Step 1/3: Reading text (EasyOCR)...")
                progress_bar.progress(p_base + 0.1 / total_pages)
                ocr_res = run_easyocr(page_img)
                ocr_text = "\n".join([item['text'] for item in ocr_res])
                all_ocr_texts.append(ocr_text)
                
                # 2. Logo/Stamp (Grounding DINO)
                status_text.markdown(f"Processing Page {page_num}/{total_pages} - Step 2/3: Detecting Company Logo & Stamps (Grounding DINO)...")
                progress_bar.progress(p_base + 0.5 / total_pages)
                dino_res = run_grounding_dino(
                    page_img, 
                    text_prompt="company logo. company stamp. company seal.",
                    box_threshold=dino_box_thresh,
                    text_threshold=dino_text_thresh
                )
                
                # 3. Signature (YOLOS)
                status_text.markdown(f"Processing Page {page_num}/{total_pages} - Step 3/3: Detecting handwritten signatures (YOLOS)...")
                progress_bar.progress(p_base + 0.8 / total_pages)
                sig_res = run_signature_detection(page_img, threshold=yolos_thresh)
                
                # Store raw results for layout mapping later
                processed_pages[page_idx] = {
                    'ocr': ocr_res,
                    'ocr_text': ocr_text,
                    'signatures': sig_res,
                    'dino': dino_res
                }
                
            progress_bar.progress(1.0)
            status_text.markdown("**Processing complete! Analyzing entities...**")
            
            # Extract document-wide entities from aggregated text
            company, grantor, grantees = extract_master_entities(all_ocr_texts)
            st.session_state.master_entities = {
                'company': company,
                'grantor': grantor,
                'grantees': grantees
            }
            
            # Map signatures using spatial coordinates and master names
            for page_idx in range(total_pages):
                raw = processed_pages[page_idx]
                mapped_sigs = map_signatures_to_names(
                    ocr_results=raw['ocr'],
                    signatures=raw['signatures'],
                    grantor_name=grantor,
                    grantee_names=grantees
                )
                raw['mapped_signatures'] = mapped_sigs
                
            st.session_state.processed_data = processed_pages
            st.rerun()

# Display Results if Available
if st.session_state.processed_data is not None:
    st.markdown("---")
    st.markdown("### 📊 Step 2: Inspection and Extraction Results")
    
    entities = st.session_state.master_entities
    
    # Master entities display cards
    st.markdown("""
        <div class='entity-card'>
            <div class='section-title'>🏢 Extracted Document-Wide Entities</div>
            <div style='display: flex; flex-wrap: wrap; gap: 20px; align-items: center;'>
                <div>
                    <strong>Company Name:</strong> <span class='badge badge-company'>{}</span>
                </div>
                <div>
                    <strong>Giving POA (Grantor):</strong> <span class='badge badge-grantor'>{}</span>
                </div>
                <div>
                    <strong>Receiving POA (Grantees):</strong>
                    {}
                </div>
            </div>
        </div>
    """.format(
        entities['company'] if entities['company'] else "Not Found",
        entities['grantor'] if entities['grantor'] else "Not Found",
        "".join([f"<span class='badge badge-badge badge-grantee'>{g}</span>" for g in entities['grantees']]) if entities['grantees'] else "<span class='badge badge-grantee'>Not Found</span>"
    ), unsafe_allow_html=True)
    
    # Page-by-page selector
    total_pages = len(st.session_state.pdf_pages)
    selected_page_num = st.selectbox("Select Page to Inspect", range(1, total_pages + 1), index=0)
    page_idx = selected_page_num - 1
    
    page_img = st.session_state.pdf_pages[page_idx]
    page_data = st.session_state.processed_data[page_idx]
    
    # Prepare all annotations for visualizer
    all_detections = []
    # Signatures
    for sig in page_data['mapped_signatures']:
        all_detections.append({
            'bbox': sig['bbox'],
            'label': 'signature',
            'score': sig['score'],
            'display_name': sig['mapped_name']
        })
    # Logo & Stamp/Seal
    for det in page_data['dino']:
        all_detections.append(det)
        
    # Generate annotated image
    annotated_img = draw_annotations(page_img, all_detections)
    
    # Side-by-side display
    left_col, right_col = st.columns([5, 4])
    
    with left_col:
        st.markdown(f"#### 📄 Page {selected_page_num} Visual Detections")
        st.image(annotated_img, use_container_width=True)
        
    with right_col:
        st.markdown(f"#### 🔍 Extracted Page elements (Crops)")
        
        # 1. Company Logo
        st.markdown("<div class='section-title'>🏢 Company Logo Detection</div>", unsafe_allow_html=True)
        logos = [d for d in page_data['dino'] if d['label'] == 'logo']
        if logos:
            for i, logo in enumerate(logos):
                cropped = crop_bbox(page_img, logo['bbox'])
                st.image(cropped, caption=f"Company Logo (Confidence: {logo['score']:.2%})", width=250)
        else:
            st.info("No company logo detected on this page.")
            
        # 2. Company Stamp / Seal
        st.markdown("<div class='section-title'>💮 Stamp / Seal Detection</div>", unsafe_allow_html=True)
        stamps = [d for d in page_data['dino'] if d['label'] == 'stamp']
        if stamps:
            # Display stamp crops in horizontal columns
            stamp_cols = st.columns(min(3, len(stamps)))
            for idx, stamp in enumerate(stamps):
                col = stamp_cols[idx % 3]
                with col:
                    cropped = crop_bbox(page_img, stamp['bbox'])
                    st.image(cropped, caption=f"Stamp/Seal #{idx+1} ({stamp['score']:.2%})", use_container_width=True)
        else:
            st.info("No company stamps/seals detected on this page.")
            
        # 3. Handwritten Signatures mapped to names
        st.markdown("<div class='section-title'>✍️ Handwritten Signature Crops & Signer Mapping</div>", unsafe_allow_html=True)
        mapped_sigs = page_data['mapped_signatures']
        
        if mapped_sigs:
            for idx, sig in enumerate(mapped_sigs):
                with st.container():
                    cropped = crop_bbox(page_img, sig['bbox'])
                    
                    # Layout signature and details side-by-side
                    sig_col1, sig_col2 = st.columns([4, 5])
                    with sig_col1:
                        st.markdown("<div class='crop-container'>", unsafe_allow_html=True)
                        st.image(cropped, use_container_width=True)
                        st.markdown(f"**Signature #{idx+1} Crop**")
                        st.markdown("</div>", unsafe_allow_html=True)
                    with sig_col2:
                        role_class = "badge-grantor" if sig['role'] == "Grantor" else ("badge-grantee" if sig['role'] == "Grantee" else "badge-company")
                        
                        st.markdown(f"""
                            **Mapped Signer Name:**
                            ### {sig['mapped_name']}
                            
                            **Role Anchor:**
                            <span class='badge {role_class}'>{sig['role']}</span>
                            
                            *Detection Confidence: {sig['score']:.2%}*
                        """, unsafe_allow_html=True)
                    st.markdown("---")
        else:
            st.info("No handwritten signatures detected on this page.")
            
        # 4. Raw Page OCR Text Expander
        with st.expander("📄 View Page OCR Raw Text"):
            st.text_area("OCR Text Lines", page_data['ocr_text'], height=250)
            
        # 5. Raw Detections JSON Expander
        with st.expander("⚙️ View Page Raw Bounding Boxes"):
            st.json({
                'signatures': page_data['mapped_signatures'],
                'logos_and_stamps': page_data['dino']
            })
