import torch
import numpy as np
import re
import pytesseract
from pdf2image import convert_from_path


def preprocess_data(file_path):
    """Extract text using OCR"""
    print(f"   [OCR] Converting PDF to images: {file_path}...")
    
    try:
        images = convert_from_path(file_path)
        
        full_text = ""
        for i, image in enumerate(images, 1):
            print(f"   [OCR] Scanning page {i}/{len(images)}...")
            page_text = pytesseract.image_to_string(image)
            full_text += page_text + " "
        
        full_text = full_text.replace("\n", " ").replace("\f", " ")
        full_text = re.sub(r'\s+', ' ', full_text).strip()
        
        print(f"   [Success] OCR extracted {len(full_text)} characters.")
        return full_text
        
    except Exception as e:
        print(f"   [Error] OCR failed: {e}")
        return ""


def tokenize_resume(text, tokenizer, max_len):
    tok = tokenizer(
        text, 
        max_length=max_len, 
        return_offsets_mapping=True, 
        padding='max_length', 
        truncation=True
    )

    return {
        'input_ids': torch.tensor(tok['input_ids'], dtype=torch.long),
        'token_type_ids': torch.tensor(tok['token_type_ids'], dtype=torch.long),
        'attention_mask': torch.tensor(tok['attention_mask'], dtype=torch.long),
        'offset_mapping': tok['offset_mapping']
    }


def split_text_into_chunks(text, tokenizer, max_len=450, overlap=50):
    """
    Split text into overlapping chunks based on character positions
    
    Args:
        text: Full CV text
        tokenizer: BERT tokenizer
        max_len: Maximum tokens per chunk (leave room for special tokens)
        overlap: Number of tokens to overlap between chunks
    
    Returns:
        List of (chunk_text, start_offset) tuples
    """
    # Tokenize full text to see how long it is
    full_tokens = tokenizer(text, return_offsets_mapping=True, add_special_tokens=False)
    token_count = len(full_tokens['input_ids'])
    
    # If text fits in one chunk, return it
    if token_count <= max_len:
        return [(text, 0)]
    
    chunks = []
    offset_mapping = full_tokens['offset_mapping']
    
    start_idx = 0
    
    while start_idx < token_count:
        # Get end index for this chunk
        end_idx = min(start_idx + max_len, token_count)
        
        # Get character positions from offset mapping
        char_start = offset_mapping[start_idx][0]
        char_end = offset_mapping[end_idx - 1][1]
        
        # Extract chunk text
        chunk_text = text[char_start:char_end]
        chunks.append((chunk_text, char_start))
        
        # Move to next chunk with overlap
        start_idx += (max_len - overlap)
    
    return chunks


def merge_overlapping_entities(entities, threshold=5):
    """
    Merge duplicate entities that appear in overlapping chunks
    
    Args:
        entities: List of entity dicts with 'start', 'end', 'entity' (NO 'text' yet)
        threshold: Maximum character distance to consider entities as duplicates
    
    Returns:
        Deduplicated list of entities
    """
    if not entities:
        return []
    
    # Sort by start position
    sorted_entities = sorted(entities, key=lambda x: x['start'])
    
    merged = []
    current = sorted_entities[0].copy()
    
    for next_ent in sorted_entities[1:]:
        # Check if same entity type and overlapping or very close
        if (current['entity'] == next_ent['entity'] and 
            next_ent['start'] - current['end'] <= threshold):
            # Merge - extend the current entity
            current['end'] = max(current['end'], next_ent['end'])
            # Don't try to access 'text' - it doesn't exist yet!
        else:
            # No overlap - add current and start new
            merged.append(current)
            current = next_ent.copy()
    
    merged.append(current)
    
    return merged


tags_vals = ["UNKNOWN", "O", "Name", "Degree", "Skills", "College Name", "Email Address",
             "Designation", "Companies worked at", "Graduation Year", "Years of Experience", "Location"]
idx2tag = {i: t for i, t in enumerate(tags_vals)}
restricted_labels = ["UNKNOWN", "O"] 


def predict(model, tokenizer, idx2tag, device, test_resume, max_len=500):
    """
    Predict entities from CV text using sliding window for long documents
    
    Args:
        model: BERT NER model
        tokenizer: BERT tokenizer
        idx2tag: Index to tag mapping
        device: torch device
        test_resume: Full CV text
        max_len: Maximum tokens per chunk
    
    Returns:
        List of entities with deduplicated results
    """
    model.eval()
    
    # Split text into overlapping chunks
    chunks = split_text_into_chunks(test_resume, tokenizer, max_len=450, overlap=50)
    
    print(f"   [Info] Processing {len(chunks)} chunk(s)...")
    
    all_entities = []
    
    # Process each chunk
    for i, (chunk_text, char_offset) in enumerate(chunks):
        print(f"   [Processing] Chunk {i+1}/{len(chunks)} (starting at char {char_offset})...")
        
        # Tokenize this chunk
        data = tokenize_resume(chunk_text, tokenizer, max_len)
        
        input_ids = data['input_ids'].unsqueeze(0).to(device)
        input_mask = data['attention_mask'].unsqueeze(0).to(device)
        
        with torch.no_grad():
            outputs = model(input_ids, token_type_ids=None, attention_mask=input_mask, return_dict=True)
            logits = outputs.logits

        logits = logits.cpu().detach().numpy()
        label_ids = np.argmax(logits, axis=2)

        # Extract entities from this chunk
        chunk_entities = []
        for label_id, offset in zip(label_ids[0], data['offset_mapping']):
            curr_id = idx2tag[label_id]
            curr_start = offset[0]
            curr_end = offset[1]
            
            if curr_start == 0 and curr_end == 0:
                continue
                
            if curr_id not in restricted_labels:
                # Adjust positions to global text coordinates
                global_start = char_offset + curr_start
                global_end = char_offset + curr_end
                
                if len(chunk_entities) > 0 and chunk_entities[-1]['entity'] == curr_id and (global_start - chunk_entities[-1]['end']) <= 1:
                    chunk_entities[-1]['end'] = global_end
                else:
                    chunk_entities.append({
                        'entity': curr_id, 
                        'start': global_start, 
                        'end': global_end
                    })
        
        all_entities.extend(chunk_entities)
    
    # Merge overlapping entities from different chunks
    print(f"   [Merging] Found {len(all_entities)} entities, merging overlaps...")
    merged_entities = merge_overlapping_entities(all_entities, threshold=5)
    
    # Add text to entities
    final_results = []
    for ent in merged_entities:
        ent['text'] = test_resume[ent['start']:ent['end']]
        final_results.append(ent)
    
    print(f"   [Done] {len(final_results)} unique entities after merging.")
    
    return final_results