import fitz  # PyMuPDF
import io
from PIL import Image
import time

# Import pipeline modules
from models import run_easyocr, run_signature_detection, run_grounding_dino
from extractor import extract_master_entities, map_signatures_to_names

def verify():
    print("--- Pipeline Verification Started ---")
    start_time = time.time()
    
    # 1. Load mock PDF and render page 2 (where signatures and stamps reside)
    pdf_path = "mock_power_of_attorney.pdf"
    print(f"Loading {pdf_path}...")
    doc = fitz.open(pdf_path)
    
    # Render all pages for entity text extraction
    ocr_texts = []
    page_images = []
    
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=150)
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        page_images.append(img)
        
        print(f"Running EasyOCR on Page {i+1}...")
        ocr_res = run_easyocr(img)
        ocr_text = "\n".join([item['text'] for item in ocr_res])
        ocr_texts.append(ocr_text)
        
        # Save page 2 data for testing detection
        if i == 1:
            page_2_ocr = ocr_res
            
    # Extract master entities
    print("Extracting document-wide entities...")
    company, grantor, grantees = extract_master_entities(ocr_texts)
    print(f"Company: {company}")
    print(f"Grantor: {grantor}")
    print(f"Grantees: {grantees}")
    
    # 2. Run detections on Page 2
    page_2_img = page_images[1]
    
    print("Running YOLOS Signature Detection on Page 2...")
    sig_start = time.time()
    sigs = run_signature_detection(page_2_img, threshold=0.3)
    print(f"Found {len(sigs)} signatures in {time.time() - sig_start:.2f} seconds.")
    for idx, sig in enumerate(sigs):
        print(f"  Signature #{idx+1}: Box {sig['bbox']}, Conf {sig['score']:.2%}")
        
    print("Running Grounding DINO Logo/Stamp Detection on Page 2...")
    dino_start = time.time()
    dino_res = run_grounding_dino(page_2_img, text_prompt="company logo. company stamp. company seal.")
    print(f"Found {len(dino_res)} stamps/logos in {time.time() - dino_start:.2f} seconds.")
    for idx, det in enumerate(dino_res):
        print(f"  Det #{idx+1}: Label {det['label']}, Box {det['bbox']}, Conf {det['score']:.2%}")
        
    # 3. Test mapping
    print("Testing spatial mapping on Page 2...")
    mapped = map_signatures_to_names(
        ocr_results=page_2_ocr,
        signatures=sigs,
        grantor_name=grantor,
        grantee_names=grantees
    )
    for idx, map_item in enumerate(mapped):
        print(f"  Mapped Sig #{idx+1} -> Name: {map_item['mapped_name']}, Role: {map_item['role']}, Conf: {map_item['score']:.2%}")
        
    print(f"\nVerification successfully completed in {time.time() - start_time:.2f} seconds!")

if __name__ == "__main__":
    verify()
