import re
import numpy as np

def clean_name(name_str):
    """Cleans up a candidate name string, removing formatting noise and validation check."""
    if not name_str:
        return None
        
    # Remove leading/trailing formatting punctuation and helper words
    name = name_str.strip()
    name = re.sub(r'^(?:and|to|appoint|appoints|residing at|residing|hereinafter|acting|appointing|appointee)\s+', '', name, flags=re.IGNORECASE)
    name = re.sub(r'\s+(?:residing|hereinafter|acting|and|to|is|was|were|appointed).*$', '', name, flags=re.IGNORECASE)
    name = re.sub(r'[.,\/#!$%\^&\*;:{}=\-_`~()\'"\[\]]', '', name)
    name = name.strip()
    
    # Split into words and validate capitalized structure
    words = [w for w in name.split() if w]
    if len(words) < 2:
        return None
        
    # Check that at least two words are capitalized or all-caps
    valid_words = 0
    for w in words:
        if w[0].isupper() or w.isupper():
            valid_words += 1
            
    if valid_words >= 2:
        return " ".join(words)
        
    return None

def extract_master_entities(all_ocr_text_by_page):
    """
    Scans the OCR text from all pages to build a master list of entities.
    Returns:
    - company_name: str or None
    - grantor_name: str or None
    - grantee_names: list of str
    """
    full_text = "\n".join(all_ocr_text_by_page)
    
    # 1. Extract Company Name
    company_name = None
    # Look for capitalized words ending with LLC, INC, CORP, etc.
    company_patterns = [
        r'\b([A-Z0-9\s,\.&-]{3,}\s+(?:INC|LLC|CO|CORP|CORPORATION|LIMITED|LTD|PTE\.?\s+LTD\.?))\b',
        r'(?:by|between)\s+([A-Z0-9\s,\.&-]{3,}\s+(?:INC|LLC|CO|CORP|CORPORATION|LIMITED|LTD|PTE\.?\s+LTD\.?))\b'
    ]
    for pattern in company_patterns:
        matches = re.findall(pattern, full_text, re.IGNORECASE)
        for match in matches:
            cleaned = match.strip().strip(',. ')
            if cleaned and len(cleaned.split()) >= 2:
                # Avoid matching simple address parts
                if not any(addr in cleaned.lower() for addr in ['street', 'avenue', 'way', 'suite', 'floor', 'road']):
                    company_name = cleaned
                    break
        if company_name:
            break
            
    # 2. Extract Grantor Name
    grantor_name = None
    grantor_patterns = [
        r'I,\s*([A-Za-z\s]+?)(?:[;,]|\s+acting|\s+do\s+hereby\s+appoint|\s+residing)',
        r'([A-Za-z0-9\s]+?)\s*\(hereinafter\s+referred\s+to\s+as\s+the\s+[\'"]?Principal[\'"]?\)',
        r'([A-Za-z0-9\s]+?)\s*\(hereinafter\s+referred\s+to\s+as\s+the\s+[\'"]?Grantor[\'"]?\)',
        r'(?:Principal|Grantor|Donor):\s*([A-Za-z\s]+)',
        r'Signature\s+of\s+Grantor:\s*([A-Za-z\s]+)'
    ]
    for pattern in grantor_patterns:
        matches = re.findall(pattern, full_text)
        for match in matches:
            cleaned = clean_name(match)
            if cleaned:
                # Make sure it's not the company name
                if company_name and cleaned.lower() in company_name.lower():
                    continue
                grantor_name = cleaned
                break
        if grantor_name:
            break
            
    # 3. Extract Grantees (can be multiple)
    grantee_names = []
    
    # Check for numbered lists first, like: 1. JANE SMITH, 2. ROBERT JOHNSON
    numbered_matches = re.findall(r'(?:\d+\.\s*|-\s*)([A-Z][A-Za-z\s]{3,100}?)(?:,|\s+Vice|\s+Chief|\s+residing|\s+residence|\n)', full_text)
    for match in numbered_matches:
        cleaned = clean_name(match)
        if cleaned and cleaned not in grantee_names:
            if (not grantor_name or cleaned.lower() != grantor_name.lower()) and (not company_name or cleaned.lower() not in company_name.lower()):
                grantee_names.append(cleaned)
                
    # Fallback to other patterns
    grantee_patterns = [
        r'appoint\s+([A-Z][A-Za-z\s,\.]+?)\s*(?:,|\s+as\s+my|\s+residing|\s+to\s+be)',
        r'appoint\s+and\s+constitute\s+([A-Z][A-Za-z\s,\.]+?)\s*(?:,|\s+as\s+my|\s+residing|\s+to\s+be)',
        r'(?:Attorney-in-Fact|Agent|Grantee):\s*([A-Z][A-Za-z\s]+)',
        r'([A-Z0-9\s]+?)\s*\(hereinafter\s+referred\s+to\s+as\s+the\s+[\'"]?(?:Attorney-in-Fact|Agent|Grantee)[\'"]?\)'
    ]
    if len(grantee_names) == 0:
        for pattern in grantee_patterns:
            matches = re.findall(pattern, full_text)
            for match in matches:
                # Handle comma separated names like "Jane Smith and Robert Johnson"
                sub_names = re.split(r'\s+and\s+|\s*,\s*', match)
                for sub in sub_names:
                    cleaned = clean_name(sub)
                    if cleaned and cleaned not in grantee_names:
                        if (not grantor_name or cleaned.lower() != grantor_name.lower()) and (not company_name or cleaned.lower() not in company_name.lower()):
                            grantee_names.append(cleaned)
            if len(grantee_names) > 0:
                break
                
    return company_name, grantor_name, grantee_names

def map_signatures_to_names(ocr_results, signatures, grantor_name, grantee_names):
    """
    Maps detected signature bounding boxes on a page to candidate printed names.
    
    Parameters:
    - ocr_results: List of dicts, each with {'text': str, 'bbox': [xmin, ymin, xmax, ymax], ...}
    - signatures: List of dicts, each with {'bbox': [xmin, ymin, xmax, ymax], ...}
    - grantor_name: str or None
    - grantee_names: list of str
    
    Returns:
    - List of dicts, each representing a signature with its mapped signer name and role.
    """
    mapped_signatures = []
    if not signatures:
        return mapped_signatures
        
    # Build list of name anchors from OCR text on this specific page
    anchors = []
    
    for ocr in ocr_results:
        text = ocr['text'].strip()
        text_lower = text.lower()
        bbox = ocr['bbox']
        
        # Check if the text matches Grantor or Grantee names, or key roles
        matched_role = None
        matched_name = None
        
        # 1. Match Grantor
        if grantor_name and grantor_name.lower() in text_lower:
            matched_name = grantor_name
            matched_role = "Grantor"
        elif "grantor" in text_lower or "principal" in text_lower:
            matched_name = grantor_name if grantor_name else "Grantor"
            matched_role = "Grantor"
            
        # 2. Match Grantees
        if not matched_role:
            for g_name in grantee_names:
                if g_name.lower() in text_lower:
                    matched_name = g_name
                    matched_role = "Grantee"
                    break
            if not matched_role:
                if "grantee" in text_lower or "attorney-in-fact" in text_lower or "agent" in text_lower:
                    matched_name = "Grantee"
                    matched_role = "Grantee"
                    
        # 3. Match generic names/signers in the text (like "Name: JOHNATHAN DOE")
        if not matched_role:
            # Look for lines indicating a name field
            name_field_match = re.search(r'(?:Name|By|Signature of):\s*([A-Z][A-Za-z\s]+)', text, re.IGNORECASE)
            if name_field_match:
                cleaned = clean_name(name_field_match.group(1))
                if cleaned:
                    matched_name = cleaned
                    matched_role = "Signer"
                    
        if matched_role:
            anchors.append({
                'name': matched_name,
                'role': matched_role,
                'bbox': bbox,
                'text': text
            })
            
    # Map each signature to the closest anchor
    # Distances are weighted to favor vertical alignment (signature above printed name)
    for i, sig in enumerate(signatures):
        sig_bbox = sig['bbox']
        sig_cx = (sig_bbox[0] + sig_bbox[2]) / 2
        sig_cy = (sig_bbox[1] + sig_bbox[3]) / 2
        
        best_anchor = None
        min_dist = float('inf')
        
        for anchor in anchors:
            anc_bbox = anchor['bbox']
            anc_cx = (anc_bbox[0] + anc_bbox[2]) / 2
            anc_cy = (anc_bbox[1] + anc_bbox[3]) / 2
            
            dx = anc_cx - sig_cx
            dy = anc_cy - sig_cy  # dy > 0 means anchor is below signature
            
            # Distance metric:
            # We want to strongly favor vertical columns (penalize horizontal dx)
            # We also prefer anchor below signature (dy > 0)
            if dy >= 0:
                # Anchor is below signature (normal layout)
                dist = np.sqrt(3.0 * (dx ** 2) + 1.0 * (dy ** 2))
            else:
                # Anchor is above signature (less common, penalize vertical distance)
                dist = np.sqrt(3.0 * (dx ** 2) + 5.0 * (dy ** 2))
                
            if dist < min_dist:
                min_dist = dist
                best_anchor = anchor
                
        # Maximum allowed physical distance to match a signature to a printed name
        # Prevent matching signatures to names across the entire page
        MAX_MATCH_DIST = 350.0 
        
        if best_anchor and min_dist <= MAX_MATCH_DIST:
            mapped_name = best_anchor['name']
            mapped_role = best_anchor['role']
        else:
            mapped_name = "Unassigned Signature"
            mapped_role = f"Signer {i+1}"
            
        mapped_signatures.append({
            'bbox': sig_bbox,
            'score': sig['score'],
            'label': sig['label'],
            'mapped_name': mapped_name,
            'role': mapped_role,
            'distance': min_dist
        })
        
    return mapped_signatures
