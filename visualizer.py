from PIL import Image, ImageDraw, ImageFont
import numpy as np

def draw_annotations(image, detections, box_colors=None):
    """
    Draws annotated bounding boxes and labels on the image.
    
    Parameters:
    - image: PIL Image
    - detections: List of dicts, each with:
        'bbox': [xmin, ymin, xmax, ymax]
        'label': string (e.g., 'signature', 'logo', 'stamp')
        'score': float
        'display_name': optional string to append to label (e.g., mapped name)
    - box_colors: Dict mapping labels to color tuples or hex strings.
    
    Returns:
    - PIL Image with annotations
    """
    if box_colors is None:
        box_colors = {
            'signature': '#ef4444',  # Red
            'logo': '#3b82f6',       # Blue
            'stamp': '#10b981',      # Green
            'seal': '#10b981',       # Green (same as stamp)
            'default': '#f59e0b'     # Amber
        }
        
    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)
    
    # Try to load a clean font, fallback to default
    try:
        # Load a default true type font if possible
        font = ImageFont.load_default()
    except Exception:
        font = None
        
    for det in detections:
        bbox = det['bbox']
        label = det['label'].lower()
        score = det.get('score', 0.0)
        display_name = det.get('display_name', '')
        
        # Determine color
        color = box_colors.get(label, box_colors['default'])
        
        # Get coordinates
        xmin, ymin, xmax, ymax = bbox
        
        # Draw thick box border
        for offset in range(3):
            draw.rectangle([xmin - offset, ymin - offset, xmax + offset, ymax + offset], outline=color)
            
        # Draw label background and text
        score_text = f" {score:.2f}" if score > 0 else ""
        label_text = f"{det['label'].upper()}{score_text}"
        if display_name:
            label_text += f": {display_name}"
            
        # Get text size
        try:
            text_bbox = draw.textbbox((xmin, ymin), label_text, font=font)
            text_w = text_bbox[2] - text_bbox[0]
            text_h = text_bbox[3] - text_bbox[1]
        except AttributeError:
            # Fallback for older PIL versions
            text_w, text_h = draw.textsize(label_text, font=font) if hasattr(draw, 'textsize') else (100, 15)
            
        # Draw background label box
        draw.rectangle([xmin - 1, ymin - text_h - 4, xmin + text_w + 6, ymin], fill=color)
        
        # Draw text in white
        draw.text((xmin + 3, ymin - text_h - 2), label_text, fill='#ffffff', font=font)
        
    return annotated

def crop_bbox(image, bbox, padding=15):
    """
    Crops a bounding box from the PIL image with optional padding.
    
    Parameters:
    - image: PIL Image
    - bbox: [xmin, ymin, xmax, ymax]
    - padding: int, pixels of padding to add around the box
    
    Returns:
    - PIL Image cropped
    """
    w, h = image.size
    xmin, ymin, xmax, ymax = bbox
    
    # Add padding and clamp to image dimensions
    xmin = max(0, int(xmin - padding))
    ymin = max(0, int(ymin - padding))
    xmax = min(w, int(xmax + padding))
    ymax = min(h, int(ymax + padding))
    
    return image.crop((xmin, ymin, xmax, ymax))
