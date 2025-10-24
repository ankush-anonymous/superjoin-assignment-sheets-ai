from sentence_transformers import SentenceTransformer

# Load embedding model once
model = SentenceTransformer("all-MiniLM-L6-v2")  # or Gemini embedding equivalent

def generate_embeddings(metadata):
    """Generate embeddings for each cell and store in metadata."""
    for cell in metadata:
        # Include header path, concept, and value for better semantic matching
        text_to_embed = " ".join(cell.get("header_path", [])) + " " + str(cell.get("concept", "")) + " " + str(cell.get("value", ""))
        cell["embedding"] = model.encode(text_to_embed).tolist()  # <-- use 'model' not 'encoder'

    return metadata

def generate_query_embedding(query):
    """Generate embedding vector for a user query."""
    return model.encode(query).tolist()
