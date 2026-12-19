"""Download required Hugging Face models for FocusLearn backend."""

import os
from transformers import AutoModelForImageClassification, AutoConfig

# Set environment variable to avoid OpenMP conflict
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'

print("Downloading Hugging Face models...")
print("=" * 60)

model_id = "trpakov/vit-face-expression"

try:
    print(f"\n1. Downloading model config: {model_id}")
    config = AutoConfig.from_pretrained(model_id)
    print(f"   ✓ Config downloaded successfully")
    
    print(f"\n2. Downloading model weights: {model_id}")
    model = AutoModelForImageClassification.from_pretrained(
        model_id,
        config=config
    )
    print(f"   ✓ Model downloaded successfully")
    
    print("\n" + "=" * 60)
    print("✓ All models downloaded successfully!")
    print("Models are cached and ready to use.")
    print("=" * 60)
    
except Exception as e:
    print(f"\n✗ Error downloading models: {e}")
    print("\nPlease check your internet connection and try again.")
    exit(1)
