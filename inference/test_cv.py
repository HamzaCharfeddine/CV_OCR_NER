import torch
from transformers import BertTokenizerFast, BertForTokenClassification
from utils import preprocess_data, predict, idx2tag
from entity_postprocessor import EntityPostProcessor

# --- CONFIG ---
PDF_PATH = "cvs/81.pdf"  # <--- PUT YOUR PDF FILENAME HERE
MODEL_PATH = "model-state.bin"
MAX_LEN = 500
NUM_LABELS = 12

def main():
    # 1. Setup Device
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}\n")
    
    # 2. Load Tokenizer & Model
    print("Loading model...")
    tokenizer = BertTokenizerFast.from_pretrained('bert-base-uncased', lowercase=True)
    
    model = BertForTokenClassification.from_pretrained('bert-base-uncased', num_labels=NUM_LABELS)
    state_dict = torch.load(MODEL_PATH, map_location=device)
    model.load_state_dict(state_dict['model_state_dict'])
    model.to(device)
    print("Model loaded successfully!\n")
    
    processor = EntityPostProcessor()
    
    # 4. Process PDF
    print(f"Processing: {PDF_PATH}...")
    try:
        # Extract text from PDF
        resume_text = preprocess_data(PDF_PATH)
        print(f"✓ Extracted {len(resume_text)} characters.\n")
        
        # Predict entities
        raw_entities = predict(model, tokenizer, idx2tag, device, resume_text, MAX_LEN)
        print(f"✓ Found {len(raw_entities)} raw entities.\n")
        
        # Post-process entities
        structured_cv = processor.process_entities(raw_entities)
        
                
        print("\n" + "="*60)
        print(" CV DATA (After Post-Processing)")
        print("="*60)
        print(processor.to_json(structured_cv, indent=2))
        
        # 6. Save to file
        output_file = PDF_PATH.replace('.pdf', '_parsed.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(processor.to_json(structured_cv, indent=2))
        print(f"\n✓ Saved to: {output_file}")
        
    except FileNotFoundError:
        print(f"❌ Error: File not found - {PDF_PATH}")
        print("Make sure the PDF exists in the specified folder.")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()
