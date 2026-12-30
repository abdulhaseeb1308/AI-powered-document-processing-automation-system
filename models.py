import torch
from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection, pipeline
import easyocr
import numpy as np
from PIL import Image
import streamlit as st

@st.cache_resource(show_spinner=False)
def load_easyocr_reader():
    """Loads and caches the EasyOCR Reader for English."""
    # We specify gpu=False because CUDA is not available on this machine
    return easyocr.Reader(['en'], gpu=False)

@st.cache_resource(show_spinner=False)
def load_yolos_pipeline():
    """Loads and caches the YOLOS signature detection pipeline."""
    # Using transformers pipeline makes inference and post-processing trivial
    return pipeline(
        task="object-detection",
        model="mdefrance/yolos-base-signature-detection",
        device=-1  # Force CPU
    )

@st.cache_resource(show_spinner=False)
def load_grounding_dino():
    """Loads and caches the Grounding DINO model and processor."""
    model_id = "IDEA-Research/grounding-dino-tiny"
    processor = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).to("cpu")
    return processor, model

def run_easyocr(image):
    """
    Runs EasyOCR on a PIL Image or numpy array.
    Returns a list of dicts: [{'text': str, 'bbox': [xmin, ymin, xmax, ymax], 'confidence': float}]
    """
    reader = load_easyocr_reader()
    
    # Convert PIL Image to numpy array if needed
    if isinstance(image, Image.Image):
        image_np = np.array(image.convert("RGB"))
    else:
        image_np = image
        
    results = reader.readtext(image_np)
    
    parsed_results = []
    for coords, text, conf in results:
        # coords is [[x_min, y_min], [x_max, y_min], [x_max, y_max], [x_min, y_max]]
        xs = [pt[0] for pt in coords]
        ys = [pt[1] for pt in coords]
        xmin, ymin, xmax, ymax = min(xs), min(ys), max(xs), max(ys)
        
        parsed_results.append({
            'text': text,
            'bbox': [float(xmin), float(ymin), float(xmax), float(ymax)],
            'confidence': float(conf)
        })
        
    return parsed_results

def run_signature_detection(image, threshold=0.3):
    """
    Runs YOLOS signature detection on PIL Image.
    Returns a list of dicts: [{'bbox': [xmin, ymin, xmax, ymax], 'score': float, 'label': 'signature'}]
    """
    yolos = load_yolos_pipeline()
    
    # YOLOS pipeline takes PIL Image directly
    predictions = yolos(image)
    
    signatures = []
    for pred in predictions:
        score = pred['score']
        if score >= threshold:
            box = pred['box']
            # box has xmin, ymin, xmax, ymax
            signatures.append({
                'bbox': [float(box['xmin']), float(box['ymin']), float(box['xmax']), float(box['ymax'])],
                'score': float(score),
                'label': 'signature'
            })
            
    return signatures

def run_grounding_dino(image, text_prompt="company logo. company stamp. company seal.", box_threshold=0.35, text_threshold=0.25):
    """
    Runs Grounding DINO on PIL Image for zero-shot detection.
    Returns a list of dicts: [{'bbox': [xmin, ymin, xmax, ymax], 'score': float, 'label': str}]
    """
    processor, model = load_grounding_dino()
    
    # Grounding DINO text queries must be lowercase and end with a dot
    text_prompt = text_prompt.lower().strip()
    if not text_prompt.endswith('.'):
        text_prompt += '.'
        
    # Preprocess inputs
    inputs = processor(images=image, text=text_prompt, return_tensors="pt").to("cpu")
    
    # Run inference
    with torch.no_grad():
        outputs = model(**inputs)
        
    # Post-process detection results
    results = processor.post_process_grounded_object_detection(
        outputs,
        inputs.input_ids,
        threshold=box_threshold,
        text_threshold=text_threshold,
        target_sizes=[image.size[::-1]]
    )[0]
    
    detections = []
    scores = results["scores"].tolist()
    labels = results["labels"]
    boxes = results["boxes"].tolist()
    
    for score, label, box in zip(scores, labels, boxes):
        # Grounding DINO labels can sometimes contain space/subtokens, clean it
        cleaned_label = label.replace('.', '').strip()
        
        # Calculate aspect ratio of the bounding box
        box_w = box[2] - box[0]
        box_h = box[3] - box[1]
        aspect_ratio = box_w / box_h if box_h > 0 else 1.0
        
        # We only care about logo and stamp/seal
        category = 'default'
        cleaned_label_lower = cleaned_label.lower()
        if 'stamp' in cleaned_label_lower or 'seal' in cleaned_label_lower:
            category = 'stamp'
        elif 'logo' in cleaned_label_lower:
            # Geometric Heuristic:
            # Stamps/seals are round or square (aspect ratio near 1.0)
            # Corporate logos are usually wide banners (aspect ratio wide)
            if 0.7 <= aspect_ratio <= 1.4:
                category = 'stamp'
            else:
                category = 'logo'
            
        detections.append({
            'bbox': [float(box[0]), float(box[1]), float(box[2]), float(box[3])],
            'score': float(score),
            'label': category
        })
        
    return detections
