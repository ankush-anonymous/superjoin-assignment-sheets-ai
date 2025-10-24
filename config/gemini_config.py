import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

def setup_gemini():
    """
    Initialize Gemini model using API key and a correct model name.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("❌ GEMINI_API_KEY not found in environment variables.")
    
    # --- The fix is here! Use the short alias for the model name ---
    MODEL_NAME = "gemini-2.5-flash"  # Use this for a fast, cost-effective model
    # MODEL_NAME = "gemini-2.5-pro"  # Use this for maximum capability

    genai.configure(api_key=api_key)
    
    # Note: When using the short alias, you don't need the 'models/' prefix.
    model = genai.GenerativeModel(MODEL_NAME)
    
    return model

# Example usage (Optional, just to test the setup)
if __name__ == "__main__":
    try:
        model = setup_gemini()
        print(f"✅ Model '{model.model_name}' initialized successfully.")
        
        # Simple test
        response = model.generate_content("What is the main function of a web browser?")
        print("\n--- Model Response ---")
        print(response.text[:100] + "...")
    except ValueError as e:
        print(e)
    except Exception as e:
        print(f"An error occurred during generation: {e}")