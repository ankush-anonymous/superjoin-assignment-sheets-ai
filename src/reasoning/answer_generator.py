import json

def generate_final_answer(user_query, results, intents, model):
    """
    Use Gemini to reason over semantic matches and provide a final explanation.
    """
    context = {
        "query": user_query,
        "intents": intents,
        "matched_cells": results
    }

    prompt = f"""
    You are a spreadsheet reasoning assistant.
    The user asked: "{user_query}"

    Here are the matched cells with semantic similarity:
    {json.dumps(results[:15], indent=2)}

    Based on the data and intents {intents},
    derive a human-readable answer or reasoning summary.
    Perform any arithmetic reasoning if needed.
    """

    response = model.generate_content(prompt)
    return response.text.strip()
